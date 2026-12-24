# Task_1 - Analyzer API

import os
import json
from typing import List,Optional

import ollama
from dotenv import load_dotenv
from fastapi import FastAPI,UploadFile,File,Form,Header,HTTPException
from pydantic import BaseModel,Field

# this is for output file
BASE_DIR=os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE=os.path.join(BASE_DIR,"task_1_api_output.txt")

def log_to_file(text):
    print(text)
    with open(OUTPUT_FILE,"a",encoding="utf-8")as f:
        f.write(text+"\n")

open(OUTPUT_FILE,"w",encoding="utf-8").write("TASK_1 ANALYZER API LOG\n=====================\n\n")

app=FastAPI(title="Resume Analyzer API",version="1.0")

# pydantic model
class AnalyzeResponse(BaseModel):
    candidate_name:str
    score:int=Field(ge=0,le=100)
    matched_skills:List[str]
    missing_skills:List[str]
    reasoning:str
    token_usage:dict
    estimated_cost_usd:float

# -------- POST/analyze ---------
@app.post("/analyze",response_model=AnalyzeResponse)
async def analyze(
    resume_file:Optional[UploadFile]=File(None),
    resume_text:Optional[str]=Form(None),
    job_description:str = Form(...),
    x_api_key:Optional[str] = Header(None)
):

    # checking the api key
    check_api_key(x_api_key)

    # resume text
    final_text=""
    if resume_file:
        # Validate file type and size here
        final_text=await validate_and_read_file(resume_file)
    elif resume_text:
        final_text=resume_text
    else:
        raise HTTPException(status_code=400,detail="Please provide resume_file OR resume_text.")

    if not final_text.strip():
        raise HTTPException(status_code=400,detail="Resume is empty.")
    if not job_description.strip():
        raise HTTPException(status_code=400,detail="Job description is empty.")

    # LLM matching prompt
    prompt=f"""
Compare the resume with the job description.
Job description: {job_description}
Resume: {final_text}
Return ONLY valid JSON like:
{{"candidate_name":"name","score":0-100,"matched_skills":[],"missing_skills":[],"reasoning":"short reason"}}
"""
    response=ollama.chat(
        model="llama3.2",
        messages=[{"role":"user","content":prompt}],
        options={"temperature":0}
    )
    raw=response["message"]["content"]

    # token usage + estimated cost
    token_usage,estimated_cost=get_token_usage_and_cost(response)

    # parse llm output
    try:
        start=raw.find("{")
        end=raw.rfind("}")+1
        data=json.loads(raw[start:end])
    except:
        raise HTTPException(status_code=500,detail="LLM returned invalid JSON.Please try again.")

    # llm sometimes gives 0 score by mistake,so calculate from skills
    if data.get("score",0) == 0 and data.get("matched_skills"):
        total=len(data.get("matched_skills",[])) + len(data.get("missing_skills",[]))
        if total>0:
            data["score"]=int((len(data["matched_skills"])/total)*100)
     
    result=AnalyzeResponse(
        candidate_name=data.get("candidate_name","Unknown"),
        score=data.get("score",0),
        matched_skills=data.get("matched_skills",[]),
        missing_skills=data.get("missing_skills",[]),
        reasoning=data.get("reasoning",""),
        token_usage=token_usage,
        estimated_cost_usd=estimated_cost
    )

    log_to_file(f"POST/analyze -> 200 | Candidate: {result.candidate_name} | Score: {result.score} | Tokens: {token_usage['total_tokens']} | Cost: ${estimated_cost}")
    log_to_file(f"Response: {result.model_dump_json(indent=2)}\n")
    return result

# Validate file type and size and return clear 4xx errors
async def validate_and_read_file(resume_file:UploadFile):
    filename=resume_file.filename.lower()

    # only .txt and .pdf allowed else 400 error
    if not(filename.endswith(".txt") or filename.endswith(".pdf")):
        raise HTTPException(status_code=400,detail="Invalid file type. only .txt and .pdf allowed.")

    content=await resume_file.read()

    # max 1mb ,else 413 error
    if len(content) > 1 * 1024 * 1024:
        raise HTTPException(status_code=413,detail="File too large.Max size is 1MB.")

    if filename.endswith(".txt"):
        try:
            return content.decode("utf-8")
        except:
            raise HTTPException(status_code=400,detail="Could not read .txt file.Please upload UTF-8 text file.")

    else:
        try:
            import fitz # pdf file
            doc=fitz.open(stream=content,filetype="pdf")
            text=""
            for page in doc:
                text += page.get_text()
            return text
        except:
            raise HTTPException(status_code=400,detail="Could not read PDF.Please upload a text-based PDF.")

# load API key from .env and never return it or log it
load_dotenv()
API_KEY=os.getenv("API_KEY")

def check_api_key(x_api_key: Optional[str]):
    if not API_KEY:
        raise HTTPException(status_code=500,detail="Server API key not configured")
    if not x_api_key or x_api_key != API_KEY:
        raise HTTPException(status_code=401,detail="Invalid or missing API key")

# GET /health and a /docs example
# /doc is automatic in FastAPI
@app.get("health")
def health():
    return {"status":"ok","message":"API is running"}

# /docs example
# POST/analyze
# resume_text= "Praveena,4 years,Python,Django,SQL"
# job_description= "Python developer,need Python,Django,SQL,Git"
# Header x-api-key= atchaya1012

# Return token usage and estimated cost
def get_token_usage_and_cost(response):
    prompt_tokens=response.get("prompt_eval_count",0)
    completion_tokens=response.get("eval_count",0)
    total_tokens=prompt_tokens + completion_tokens

    estimated_cost=round((total_tokens/1000)*0.002,6)
    token_usage={
        "prompt_tokens":prompt_tokens,
        "completion_tokens":completion_tokens,
        "total_tokens":total_tokens
    }
    return token_usage,estimated_cost