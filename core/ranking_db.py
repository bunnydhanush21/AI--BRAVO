import os
import pandas as pd
import logging
from typing import Dict, Any

log = logging.getLogger("RankingDB")


class RankingDB:
    """
    Manages the data/db/rankings.xlsx file.
    Stores and ranks AI-generated strategies based on their Risk vs Reward score.
    """

    def __init__(self, filepath: str = "data/db/rankings.xlsx"):
        self.filepath = filepath
        self._ensure_directory()

    def _ensure_directory(self):
        os.makedirs(os.path.dirname(self.filepath), exist_ok=True)
        if not os.path.exists(self.filepath):
            # Create an empty dataframe with the required columns
            df = pd.DataFrame(
                columns=[
                    "Strategy_Tag",
                    "Score",
                    "Win_Rate",
                    "Expectancy",
                    "Max_Drawdown",
                    "Total_Trades",
                    "Sharpe_Ratio",
                    "JSON_Rules",
                ]
            )
            df.to_excel(self.filepath, index=False)
            log.info(f"Created new strategy database at {self.filepath}")

    def save_and_rank(self, tag: str, metrics: Dict[str, Any], rules: str):
        """
        Save a new strategy and sort the entire XLSX file top-down by Score.
        """
        try:
            df = pd.read_excel(self.filepath)

            new_row = {
                "Strategy_Tag": tag,
                "Score": metrics.get("risk_reward_score", 0),
                "Win_Rate": metrics.get("win_rate", 0),
                "Expectancy": metrics.get("expectancy", 0),
                "Max_Drawdown": metrics.get("max_drawdown", 0),
                "Total_Trades": metrics.get("total_trades", 0),
                "Sharpe_Ratio": metrics.get("sharpe_ratio", 0),
                "JSON_Rules": rules,
            }

            # Append the new row using pd.concat
            new_df = pd.DataFrame([new_row])
            df = pd.concat([df, new_df], ignore_index=True)

            # Sort the dataframe top-down by Score
            df = df.sort_values(by="Score", ascending=False)

            # Save back to XLSX
            df.to_excel(self.filepath, index=False)
            log.info(
                f"Saved {tag} to ranking database. Current Rank: {df.index[df['Strategy_Tag'] == tag].tolist()[0] + 1}"
            )

        except Exception as e:
            log.error(f"Failed to update rankings.xlsx: {e}")

    def get_top_strategies(self, limit: int = 5) -> list:
        """Retrieve the top N strategies from the database."""
        try:
            df = pd.read_excel(self.filepath)
            return df.head(limit).to_dict("records")
        except Exception as e:
            log.error(f"Failed to read rankings.xlsx: {e}")
            return []
