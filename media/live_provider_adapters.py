"""Concrete carrier and review adapters. No default route or startup."""
import asyncio
from twilio.http.http_client import TwilioHttpClient
from twilio.rest import Client
from twilio.request_validator import RequestValidator
from abenext_engage.gemini_telephone_session import connection
from gemini_review import run

def validator(route):
    return RequestValidator(route["auth_token"])

def connect(route):
    return connection(route["gemini_api_key"])

def outgoing_adapter(route):
    if route.get("authorized") is not True: raise ValueError("Route locked")
    client=Client(route["account_sid"],route["auth_token"],http_client=TwilioHttpClient(timeout=10))
    async def create(**kwargs):
        call=await asyncio.to_thread(client.calls.create,**kwargs)
        return call.sid
    return create

async def summary(route,transcript):
    config={"model":route["review_model"],"key":route["gemini_api_key"]}
    payload={"model":config["model"],"language":route["language"],"question":"Summarize this authorized call as a human-review draft. Do not invent actions or commitments.","source":{"content":transcript}}
    data=await asyncio.to_thread(run,config,payload,live=True)
    if data.get("verified") is not True: raise ValueError("Summary not confirmed")
    return data["answer"]
