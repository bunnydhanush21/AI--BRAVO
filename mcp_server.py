import logging
import asyncio
from fastmcp import FastMCP

log = logging.getLogger("BravoMCP")

def setup_mcp(exchange_instance):
    mcp = FastMCP("AIBravo-MT5")
    
    @mcp.tool()
    async def get_account_state() -> str:
        """Get the current account balance, equity, and open positions."""
        res = await exchange_instance.get_user_state()
        return str(res)

    @mcp.tool()
    async def get_current_price(symbol: str) -> str:
        """Get the current mid price (average of bid/ask) for a symbol."""
        price = await exchange_instance.get_current_price(symbol)
        return str(price)

    @mcp.tool()
    async def place_market_order(symbol: str, volume: float, type: str, stop_loss: float = 0.0, take_profit: float = 0.0) -> str:
        """
        Place a market order (BUY or SELL) for a specified financial instrument.
        
        Args:
            symbol: The trading instrument symbol (e.g., "EURUSD").
            volume: The volume of the trade operation in lots.
            type: The type of market order, either "BUY" or "SELL".
            stop_loss: Stop Loss price level (0.0 to omit).
            take_profit: Take Profit price level (0.0 to omit).
        """
        if type.upper() == "BUY":
            res = await exchange_instance.place_buy_order(symbol, volume, sl=stop_loss, tp=take_profit)
        elif type.upper() == "SELL":
            res = await exchange_instance.place_sell_order(symbol, volume, sl=stop_loss, tp=take_profit)
        else:
            return "Error: type must be BUY or SELL"
        return str(res)

    @mcp.tool()
    async def modify_position(ticket: int, stop_loss: float = 0.0, take_profit: float = 0.0) -> str:
        """
        Modify an existing position's Stop Loss (sl) or Take Profit (tp).
        
        Args:
            ticket: The position ticket number.
            stop_loss: The new Stop Loss price level (0.0 to omit).
            take_profit: The new Take Profit price level (0.0 to omit).
        """
        res = await exchange_instance.modify_position(ticket, sl=stop_loss, tp=take_profit)
        return str(res)

    @mcp.tool()
    async def close_partial(ticket: int, volume: float) -> str:
        """
        Close a specific volume of an existing position.
        
        Args:
            ticket: The position ticket number.
            volume: The volume to close in lots.
        """
        res = await exchange_instance.close_partial(ticket, volume)
        return str(res)

    @mcp.tool()
    async def close_all_positions() -> str:
        """Close all open positions."""
        res = await exchange_instance.close_all_positions()
        return str(res)

    @mcp.tool()
    async def cancel_all_pending_orders() -> str:
        """Cancel all pending (non-market) orders."""
        res = await exchange_instance.cancel_all_pending_orders()
        return str(res)

    return mcp

def run_mcp_server(exchange_instance, host="0.0.0.0", port=8080):
    mcp = setup_mcp(exchange_instance)
    log.info(f"Starting FastMCP SSE Server on {host}:{port}")
    try:
        mcp.run("sse", host=host, port=port)
    except Exception as e:
        log.error(f"Failed to start MCP server: {e}")
