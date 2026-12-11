import pandas as pd
from .startup_processing import prepare_startups, NUMERIC_COLUMNS
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score


def calculate_correlation(df, columns):
    """Calculate Pearson correlation for every pair of selected startup variables."""
    if len(columns) < 2:
        raise ValueError("Select at least two variables.")

    if len(df) < 2:
        raise ValueError("Not enough companies for correlation.")

    return df[columns].corr(method = "pearson")

def filter_companies(df, industry="All", region="All"):
    """Filter startups by selected industry and region."""

    if industry != "All":
        df = df[df["industry"] == industry]

    if region != "All":
        df = df[df["region"] == region]

    return df

def perform_clustering(df, columns, k = 4):
    if len(columns) < 2:
        raise ValueError("Select at least two variables.")

    if k < 2 or k >= len(df):
        raise ValueError("Invalid number of clusters.")

    df = df.dropna(subset=columns).copy()

    X = df[columns]

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = KMeans(n_clusters = k, random_state = 42, n_init = 10)

    df["Cluster"] = model.fit_predict(X_scaled)

    if 2 <= df["Cluster"].nunique() < len(df):
        score = silhouette_score(X_scaled, df["Cluster"])
    else:
        score = None


    return df, score


def main():
    df = pd.read_csv("data/startup_data.csv")
    df = prepare_startups(df)

    print(df["industry"].unique())
    print(df["region"].unique())

    # Test filter feature
    df = filter_companies(df, industry="IoT")

    print("Number of companies:", len(df))
    print(df["industry"].unique())

    print(df[NUMERIC_COLUMNS].dtypes)
    print(df[NUMERIC_COLUMNS].isnull().sum())

    # Correlation calculation
    correlation = calculate_correlation(df, NUMERIC_COLUMNS)
    print(correlation.round(2).to_string())

    # K-means clustering
    selected_columns = [
        "funding_amount_musd",
        "valuation_musd"
    ]

    clustered_df, score = perform_clustering(df, selected_columns, k=4)

    if score is not None:
        print("Silhouette Score:", round(score, 3))
    else:
        print("Silhouette Score: unavailable")

    print(clustered_df[["startup_name", "Cluster"]].head(10))
    print(clustered_df["Cluster"].value_counts())
    print(clustered_df.groupby("Cluster")[NUMERIC_COLUMNS].mean().round(2).to_string())


if __name__ == "__main__":
    main()