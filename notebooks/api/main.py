from fastapi import FastAPI, HTTPException, Body
from pymongo import MongoClient
import redis
import pandas as pd
import json
import os
from functools import lru_cache
import time
from kafka import KafkaProducer
from prometheus_fastapi_instrumentator import Instrumentator

app = FastAPI(title="Movie Recommender System")

Instrumentator().instrument(app).expose(app)

# --- KAFKA ---
producer = KafkaProducer(
    bootstrap_servers=['kafka:9092'],
    value_serializer=lambda x: json.dumps(x).encode('utf-8')
)

# --- DATABASE ---
# MongoDB (Batch Layer)
mongo_client = MongoClient("mongodb://mongodb:27017/")
db = mongo_client["movie_db"]
batch_collection = db["batch_recs"]

# Redis (Speed Layer)
redis_client = redis.Redis(host='redis', port=6379, db=0)

# --- LOAD METADATA ---
MOVIES_PATH = "/home/jovyan/data/movies.csv"
movies_title = {}
movies_genres = {}

if os.path.exists(MOVIES_PATH):
    df_movies = pd.read_csv(MOVIES_PATH)
    movies_title = pd.Series(df_movies.title.values, index=df_movies.movieId).to_dict()
    movies_genres = pd.Series(df_movies.genres.values, index=df_movies.movieId).to_dict()
    print("Metadata loaded successfully!")
else:
    print("Warning: movies.csv not found!")

# --- API ENDPOINTS ---
@lru_cache(maxsize=1000)
def get_movie_title(movie_id):
    return movies_title.get(movie_id, "Unknown")

@lru_cache(maxsize=1000)
def get_movies_genres(movie_id):
    return movies_genres.get(movie_id, "Unknown")

@app.get("/")
def home():
    return {"message": "Welcome to Movie Recommender System API!"}

@app.get("/recommend/{user_id}")
def get_recommendations(user_id: int):
    final_recs = []
    seen_movie_ids = set()

    # --- REAL-TIME TRENDING (SPEED LAYER) ---
    # Get trending_now
    try:
        trending_data = redis_client.get("trending_now")
        if trending_data:
            trending_ids = [int(mid) for mid in trending_data.decode().split(",")]
            
            for mid in trending_ids:
                if mid not in seen_movie_ids:
                    final_recs.append({
                        "movieId": mid,
                        "title": get_movie_title(mid),
                        "genres": get_movies_genres(mid),
                        "reason": "Hot Trending (Real-time)"
                    })
                    seen_movie_ids.add(mid)
    except Exception as e:
        print(f"Error reading Redis: {e}")

    # --- GET RECENT HISTORY ---
    try:
        recent_keys = redis_client.lrange(f"user:{user_id}:recent", 0, 4)
        if recent_keys:
            # TODO: Suggesting movies in the same genre as the one user just watched (Demo rule-based)
            pass 
    except Exception as e:
        print(f"Error reading User History: {e}")

    # --- GET BATCH RECOMMENDATION (BATCH LAYER) ---
    # ALS model result
    user_batch = batch_collection.find_one({"userId": user_id})
    
    if user_batch and "recommendations" in user_batch:
        # rating order
        recs = sorted(user_batch["recommendations"], key=lambda x: x["rating"], reverse=True)
        
        for rec in recs:
            mid = rec["movieId"]
            if mid not in seen_movie_ids:
                final_recs.append({
                    "movieId": mid,
                    "title": movies_title.get(mid, "Unknown"),
                    "genres": movies_genres.get(mid, "Unknown"),
                    "score": round(rec["rating"], 2),
                    "reason": "Personalized (Batch Model)"
                })
                seen_movie_ids.add(mid)
    
    # --- FALLBACK (COLD START) ---
    if not final_recs:
        return {"user_id": user_id, "message": "New User - No data yet", "recommendations": []}

    # Return top 20
    return {
        "user_id": user_id,
        "total_recs": len(final_recs),
        "recommendations": final_recs[:20]
    }


@app.post("/rate")
def rate_movie(user_id: int = Body(...), movie_id: int = Body(...), rating: float = Body(...)):
    data = {
        'userId': user_id,
        'movieId': movie_id,
        'rating': rating,
        'timestamp': int(time.time())
    }
    try:
        producer.send('ratings_topic', value=data)
        return {"status": "success", "message": "Rating sent to Kafka"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))