# rules_service/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from typing import Optional, List
import os
from bson import ObjectId

app = FastAPI(title="Rules Service")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

client = AsyncIOMotorClient(os.getenv("MONGO_URI", "mongodb://localhost:27017/email_intelligence"))
db = client.email_intelligence
collection = db.rules

# Helper pour convertir ObjectId → str
class PyObjectId(ObjectId):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid ObjectId")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")

class Rule(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    name: str
    enabled: bool = True
    criteria: dict
    actions: dict

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

@app.post("/api/v1/rules", response_model=Rule)
async def create_rule(rule: Rule):
    rule_dict = rule.model_dump(by_alias=True)
    if not rule_dict.get("_id"):
        rule_dict.pop("_id", None)
    result = await collection.replace_one(
        {"_id": rule_dict.get("_id") or rule.name.lower().replace(" ", "_")},
        rule_dict,
        upsert=True
    )
    return rule_dict

@app.get("/api/v1/rules", response_model=List[Rule])
async def list_rules():
    rules_list = []
    async for doc in collection.find():
        doc["_id"] = str(doc["_id"])  # Convert ObjectId → str
        rules_list.append(Rule(**doc))
    return rules_list

@app.delete("/api/v1/rules/{rule_id}")
async def delete_rule(rule_id: str):
    await collection.delete_one({"_id": rule_id})
    return {"status": "deleted"}