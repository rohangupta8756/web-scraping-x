
Architecture overview
---------------------
- Collector (snscrape) -> Redis list queue -> Worker -> Parquet sink (partitioned)
- FastAPI provides health and signals endpoints (aggregator reads Parquet)
