# 📊 Web-Scraping-X

A production-ready **Twitter scraping pipeline** built with Python, Redis, Postgres, and FastAPI.  

This project collects tweets for any given query (e.g., `#nifty50`, `#stocks`, or any custom keyword), processes them for **sentiment** and **keywords**, and stores the enriched results in both **Postgres** and **Parquet** for further analysis.  

---

## 🔹 Features
- ✅ **Playwright-based collector** – scrapes tweets reliably.  
- ✅ **Redis queues** – smooth handoff between pipeline stages.  
- ✅ **Text cleaning** – normalize tweets before analysis.  
- ✅ **Sentiment analysis** – VADER-based positive/negative/neutral scores.  
- ✅ **Keyword extraction** – spaCy-based entity/keyword detection.  
- ✅ **Postgres integration** – permanent structured storage.  
- ✅ **Parquet storage** – partitioned by date for analytics.  
- ✅ **FastAPI service** – query tweets via REST API.  
- ✅ Fully **Dockerized** – one command to run the full stack.  

---

## 🏗️ System Architecture

**1. Collector**  
Scrapes tweets from Twitter using **Playwright**, supporting login with cookies. Pushes raw tweets into **Redis**.  

**2. Worker (Cleaner)**  
Consumes raw tweets from Redis → cleans/normalizes text → pushes cleaned tweets into another Redis queue.  

**3. Analytics Processor**  
- Reads cleaned tweets.  
- Runs **sentiment analysis** (VADER).  
- Extracts **keywords** (spaCy).  
- Stores enriched tweets into **Postgres**.  
- Writes to **Parquet** files, partitioned by date.  

**4. API (FastAPI)**  
Provides REST endpoints to query tweets (raw, cleaned, enriched). Runs on **port 8000**.  

**5. Storage**  
- **Redis** → queueing.  
- **Postgres** → permanent DB.  
- **Parquet** → long-term analytics.  

---

## ⚙️ Tech Stack
- **Python 3.11**  
- **Playwright** – scraping  
- **Redis** – queue  
- **Postgres** – DB  
- **Pandas + PyArrow** – Parquet storage  
- **spaCy + VADER** – NLP  
- **FastAPI + Uvicorn** – REST API  
- **Docker + Docker Compose** – orchestration  

---

## 🚀 Setup Instructions

### Prerequisites
- Docker & Docker Compose  
- Git  

### Steps
1. Clone repo:  
   ```bash
   git clone <repo-url>
   cd web-scraping-x
2. Create .env file
3. Start everything:
    docker-compose up -d --build
4. Verify:
    docker ps
    # You should see redis, postgres, api, collector, worker, and analytics running.
5. Run Collector Manually
    python -m src.collectors.playwright_collector --query "#stocks" --limit 50 --headless
    python -m src.collectors.playwright_collector --query "#nifty50" --limit 50 --headless
6. API Docs
    # Once running, open: http://localhost:8000/docs
    # Endpoints:
    #  /tweets/raw – raw scraped tweets
    #  /tweets/cleaned – cleaned tweets
    # /tweets/enriched – enriched tweets (sentiment + keywords)
7. Results: 

    # Tweets are scraped for any keyword or hashtag.
    # Processed with sentiment analysis and keyword extraction.
    # Persisted in Postgres and Parquet.
    # Queryable via FastAPI endpoints.
