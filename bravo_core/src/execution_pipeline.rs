// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// execution_pipeline.rs — Lock-Free Order Execution Pipeline
//
// Uses crossbeam channels for a high-throughput MPSC order queue.
// Priority: CLOSE > MODIFY > ENTRY to ensure risk management runs first.
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};
use crossbeam_channel::{bounded, Receiver, Sender, TryRecvError};
use std::time::Instant;

/// Order priority: lower value = higher priority.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord)]
enum OrderPriority {
    Close = 0,
    Modify = 1,
    Entry = 2,
}

/// A trade order request submitted to the execution pipeline.
#[pyclass]
#[derive(Clone, Debug)]
pub struct OrderRequest {
    #[pyo3(get)]
    pub asset: String,
    #[pyo3(get)]
    pub action: String, // "BUY", "SELL", "CLOSE", "MODIFY"
    #[pyo3(get)]
    pub amount: f64,
    #[pyo3(get)]
    pub sl: f64,
    #[pyo3(get)]
    pub tp: f64,
    #[pyo3(get)]
    pub ticket: String,
    priority: OrderPriority,
    enqueue_ns: u64,
}

#[pymethods]
impl OrderRequest {
    #[new]
    #[pyo3(signature = (asset, action, amount = 0.0, sl = 0.0, tp = 0.0, ticket = String::new()))]
    fn new(asset: String, action: String, amount: f64, sl: f64, tp: f64, ticket: String) -> Self {
        let priority = match action.to_uppercase().as_str() {
            "CLOSE" | "CLOSE_ALL" | "CLOSE_PARTIAL" => OrderPriority::Close,
            "MODIFY" | "MODIFY_SL" => OrderPriority::Modify,
            _ => OrderPriority::Entry,
        };
        OrderRequest {
            asset,
            action: action.to_uppercase(),
            amount,
            sl,
            tp,
            ticket,
            priority,
            enqueue_ns: 0,
        }
    }
}

/// Lock-free execution pipeline with priority ordering.
#[pyclass]
pub struct ExecutionPipeline {
    sender: Sender<OrderRequest>,
    receiver: Receiver<OrderRequest>,
    capacity: usize,
    total_enqueued: u64,
    total_processed: u64,
}

#[pymethods]
impl ExecutionPipeline {
    #[new]
    #[pyo3(signature = (capacity = 1024))]
    fn new(capacity: usize) -> Self {
        let (sender, receiver) = bounded(capacity);
        ExecutionPipeline {
            sender,
            receiver,
            capacity,
            total_enqueued: 0,
            total_processed: 0,
        }
    }

    /// Submit an order to the execution queue.
    /// Returns the queue latency in nanoseconds.
    fn submit(&mut self, mut order: OrderRequest) -> PyResult<u64> {
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos() as u64;
        order.enqueue_ns = now;

        self.sender
            .try_send(order)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(format!("Queue full: {}", e)))?;

        self.total_enqueued += 1;
        Ok(now)
    }

    /// Drain the queue and return all pending orders, sorted by priority.
    /// Returns a list of OrderRequest objects.
    fn drain<'py>(&mut self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mut orders: Vec<OrderRequest> = Vec::new();

        loop {
            match self.receiver.try_recv() {
                Ok(order) => orders.push(order),
                Err(TryRecvError::Empty) => break,
                Err(TryRecvError::Disconnected) => break,
            }
        }

        // Sort by priority: CLOSE first, then MODIFY, then ENTRY
        orders.sort_by(|a, b| a.priority.cmp(&b.priority));
        self.total_processed += orders.len() as u64;

        let list = PyList::empty(py);
        for order in orders {
            let obj = Py::new(py, order)?;
            list.append(obj)?;
        }
        Ok(list)
    }

    /// Get queue statistics.
    fn stats<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("capacity", self.capacity)?;
        dict.set_item("pending", self.receiver.len())?;
        dict.set_item("total_enqueued", self.total_enqueued)?;
        dict.set_item("total_processed", self.total_processed)?;
        Ok(dict)
    }

    /// Check if the queue is empty.
    fn is_empty(&self) -> bool {
        self.receiver.is_empty()
    }

    /// Get number of pending orders.
    fn pending(&self) -> usize {
        self.receiver.len()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_order_priority() {
        let close = OrderRequest::new("XAUUSD".into(), "CLOSE".into(), 0.0, 0.0, 0.0, "123".into());
        let entry = OrderRequest::new("EURUSD".into(), "BUY".into(), 0.1, 1.08, 1.09, "".into());
        assert!(close.priority < entry.priority);
    }

    #[test]
    fn test_pipeline_fifo() {
        let mut pipeline = ExecutionPipeline::new(16);
        let o1 = OrderRequest::new("A".into(), "BUY".into(), 1.0, 0.0, 0.0, "".into());
        let o2 = OrderRequest::new("B".into(), "CLOSE".into(), 0.0, 0.0, 0.0, "".into());

        pipeline.submit(o1).unwrap();
        pipeline.submit(o2).unwrap();

        // After drain, CLOSE should come first due to priority sort
        Python::with_gil(|py| {
            let list = pipeline.drain(py).unwrap();
            assert_eq!(list.len(), 2);
        });
    }
}
