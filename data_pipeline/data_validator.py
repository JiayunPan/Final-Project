"""Validate startup tables before cleaning and analysis."""

import logging

import pandas as pd


logger = logging.getLogger(__name__)

# Column names from data/startup_data.csv.
REQUIRED_COLUMNS = [
    "Startup Name",
    "Industry",
    "Funding Rounds",
    "Funding Amount (M USD)",
    "Valuation (M USD)",
    "Revenue (M USD)",
    "Employees",
    "Market Share (%)",
    "Profitable",
    "Year Founded",
    "Region",
    "Exit Status",
]
NUMERIC_COLUMNS = [
    "Funding Rounds",
    "Funding Amount (M USD)",
    "Valuation (M USD)",
    "Revenue (M USD)",
    "Employees",
    "Market Share (%)",
    "Profitable",
    "Year Founded",
]


def validate_dataframe(df, required_columns, numeric_columns):
    """Validate the DataFrame and return valid data.

    Required columns must exist. Non-missing values that cannot be converted
    to a number are logged and those rows are removed. Missing values are
    kept. Each numeric column is then converted to a numeric data type.
    The input table is not modified.

    Args:
        df: Table to validate.
        required_columns: Column names that must exist.
        numeric_columns: Column names whose values should be numeric.

    Returns:
        DataFrame: A copy with invalid numeric rows removed and numeric
        columns converted to a numeric dtype.

    Raises:
        ValueError: If a required or numeric column is missing.
    """
    # Check that every required name exists in the DataFrame.
    missing = set(required_columns) - set(df.columns)
    if missing:
        logger.error("Missing required columns: %s", sorted(missing))
        raise ValueError(f"Columns missing: {sorted(missing)}")

    missing_numeric = [column for column in numeric_columns if column not in df.columns]
    if missing_numeric:
        logger.error("Missing numeric columns: %s", missing_numeric)
        raise ValueError(f"Columns missing: {missing_numeric}")

    validated = df.copy()
    removed_total = 0

    for column in numeric_columns:
        # Identify non-missing values that cannot be converted to a number.
        invalid_rows = []
        for index, value in validated[column].items():
            if pd.notna(value):
                try:
                    float(value)
                except (TypeError, ValueError):
                    logger.warning(
                        "Row %s, column %s cannot be converted to a number: %r",
                        index,
                        column,
                        value,
                    )
                    invalid_rows.append(index)

        # Remove rows that contain those invalid numeric values.
        if invalid_rows:
            validated = validated.drop(index=list(dict.fromkeys(invalid_rows)))
        removed_total += len(set(invalid_rows))

        # Convert each configured numeric column to a numeric data type.
        validated[column] = pd.to_numeric(validated[column])
        logger.debug(
            "Column %s: valid rows %s, deleted rows %s",
            column,
            len(validated),
            len(set(invalid_rows)),
        )

    logger.debug("Valid rows: %s. Deleted rows: %s", len(validated), removed_total)
    return validated


def validate_startup_data(df):
    """Validate a table loaded from data/startup_data.csv.

    Args:
        df: Startup table using the dataset's original column names.

    Returns:
        DataFrame: Rows that passed the startup column and numeric checks.
    """
    return validate_dataframe(df, REQUIRED_COLUMNS, NUMERIC_COLUMNS)
