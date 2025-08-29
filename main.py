from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from pymongo import MongoClient, errors
from dotenv import load_dotenv
from typing import List, Optional
from urllib.parse import quote_plus
import os

# Load environment variables from .env
load_dotenv()

MONGO_USER = os.getenv("MONGO_USER")
MONGO_PW = os.getenv("MONGO_PW")
MONGO_HOST = os.getenv("MONGO_HOST")
MONGO_DB = os.getenv("MONGO_DB", "food_recipes")

if not (MONGO_USER and MONGO_PW and MONGO_HOST):
    raise RuntimeError("❌ Missing MongoDB credentials in .env")

# Encode password (in case of special characters like @, !, #)
encoded_pw = quote_plus(MONGO_PW)
MONGO_URI = f"mongodb+srv://{MONGO_USER}:{encoded_pw}@{MONGO_HOST}/{MONGO_DB}?retryWrites=true&w=majority"

# FastAPI app
app = FastAPI(title="AI Food Recommender Backend")

# Recipe model
class Recipe(BaseModel):
    name: str
    ingredients: List[str]
    steps: List[str] = []
    tags: List[str] = []

# Mongo client init
def get_db():
    try:
        client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")  # Test connection
        print("✅ MongoDB connection successful")
        return client[MONGO_DB]
    except errors.PyMongoError as e:
        print("❌ MongoDB connection failed:", e)
        raise HTTPException(status_code=500, detail="Database connection failed")

db = get_db()
recipes_col = db.recipes

# Routes
@app.get("/")
def home():
    return {"status": "ok", "message": "Backend is running!"}

@app.post("/add_recipe")
def add_recipe(recipe: Recipe):
    try:
        recipe_dict = recipe.dict()
        recipe_dict["ingredients"] = [i.lower().strip() for i in recipe_dict["ingredients"]]
        res = recipes_col.insert_one(recipe_dict)
        return {"success": True, "message": "✅ Recipe added successfully", "inserted_id": str(res.inserted_id)}
    except errors.PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"DB insert failed: {str(e)}")

@app.get("/get_recipes")
def get_recipes(
    ingredient: str = Query(..., description="Comma-separated list of ingredients"),
    tag: Optional[str] = Query(None, description="Optional tag filter")
):
    try:
        ing_list = [i.strip().lower() for i in ingredient.split(",")]
        query = {"ingredients": {"$all": ing_list}}
        if tag:
            query["tags"] = tag.lower().strip()

        cursor = recipes_col.find(query)
        results = []
        for r in cursor:
            r["_id"] = str(r["_id"])
            results.append(r)

        return {"success": True, "count": len(results), "recipes": results}
    except errors.PyMongoError as e:
        raise HTTPException(status_code=500, detail=f"DB query failed: {str(e)}")
