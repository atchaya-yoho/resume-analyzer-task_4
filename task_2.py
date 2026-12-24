# Task_2 - Error Handling and Timeouts

import os
import json
import uuid
import time
import asyncio
from typing import List
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout

import ollama
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

# for output file
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_FILE = os.path.join(BASE_DIR, "task_2_api_output.txt")

def log(request_id, text):
    line = f"[{request_id}] {text}"
    print(line)
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")
        f.flush()

if not os.path.exists(OUTPUT_FILE):
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("=== Task 2 API Output Log ===\n")

print("Saved to:", OUTPUT_FILE)

app = FastAPI(title="Task_2 Error Handling")

# pydantic model
class AnalyzeRequest(BaseModel):
    resume_text: str
    job_description: str

#  llm errors with retry + 502/503
MAX_RETRIES = 2

def call_llm_with_retry(prompt: str, request_id: str):
    for attempt in range(1, MAX_RETRIES + 2):
        try:
            log(request_id, f"LLM attempt {attempt}")
            response = call_llm_with_timeout(prompt)
            raw = response["message"]["content"]

            if "rate limit" in raw.lower():
                raise Exception("rate limit hit")

            # Invalid json
            start = raw.find("{")
            end = raw.rfind("}") + 1
            if start == -1:
                raise ValueError("Invalid JSON")

            return json.loads(raw[start:end]), response

        except FutureTimeout:
            log(request_id, f"Attempt {attempt} - Timeout")
            if attempt == MAX_RETRIES + 1:
                log(request_id, "503 - Timeout, all retries failed")
                raise HTTPException(status_code=503, detail="Sorry, the AI is taking too long right now. Please try again.")

        except ValueError:
            log(request_id, f"Attempt {attempt} - Invalid JSON")
            if attempt == MAX_RETRIES + 1:
                log(request_id, "502 - Invalid JSON, all retries failed")
                raise HTTPException(status_code=502, detail="Sorry, the AI gave a confusing answer. Please try again.")

        except Exception as e:
            if "rate limit" in str(e).lower():
                log(request_id, f"Attempt {attempt} - Rate limit")
                if attempt == MAX_RETRIES + 1:
                    raise HTTPException(status_code=503, detail="Sorry, too many requests. Please wait a minute try again.")
                time.sleep(1)
                continue
            log(request_id, f"Attempt {attempt} - LLM error: {e}")
            if attempt == MAX_RETRIES + 1:
                raise HTTPException(status_code=502, detail="Sorry, the AI service is having a problem. Please try again.")

        time.sleep(1)

# ---------- Add a timeout to the LLM call ------------
LLM_TIMEOUT = 60

def call_llm_with_timeout(prompt: str):
    def do_call():
        return ollama.chat(model="llama3.2", messages=[{"role": "user", "content": prompt}], options={"temperature": 0})
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(do_call).result(timeout=LLM_TIMEOUT)

# ----------- Reject a resume longer than a token limit with 413 -------------
MAX_TOKENS = 2000

def check_token_limit(text: str, request_id: str):
    estimated = int(len(text.split()) * 1.33)
    log(request_id, f"Estimated tokens: {estimated} / MAX: {MAX_TOKENS}")
    if estimated > MAX_TOKENS:
        log(request_id, "413 - Resume too long")
        raise HTTPException(status_code=413, detail=f"Resume too long. Estimated {estimated} tokens, max allowed is {MAX_TOKENS}. Please shorten your resume.")

# ------------- basic logging with a request id --------------
def make_request_id():
    return str(uuid.uuid4())[:8]

@app.get("/health")
def health():
    return {"status": "ok"}

# ---------- Test 5 failure cases manually ------------
@app.post("/analyze")
def analyze(data: AnalyzeRequest):
    request_id = make_request_id()
    log(request_id, "POST /analyze - New request")

    try:
        check_token_limit(data.resume_text, request_id)

        prompt = f"Compare this resume with job description and return JSON.\nJob: {data.job_description}\nResume: {data.resume_text}"
        result, response = call_llm_with_retry(prompt, request_id)

        log(request_id, "200 - Success")
        log(request_id, f"Response: {json.dumps(result)}")
        return {"request_id": request_id, "result": result}

    except HTTPException as e:
        log(request_id, f"{e.status_code} - {e.detail}")
        raise

# ========== Bonus =============
# post/analyze-batch with a concurrency limit=3
@app.post("/analyze-batch")
async def analyze_batch(resumes: List[AnalyzeRequest]):
    request_id = make_request_id()
    log(request_id, f"POST /analyze-batch - {len(resumes)} resumes")
    semaphore = asyncio.Semaphore(3)

    async def process_one(item: AnalyzeRequest):
        async with semaphore:
            try:
                check_token_limit(item.resume_text, request_id)
                prompt = f"Compare resume with job and return JSON.\nJob: {item.job_description}\nResume: {item.resume_text}"
                result, _ = await asyncio.to_thread(call_llm_with_retry, prompt, request_id)
                return {"status": "success", "result": result}
            except HTTPException as e:
                log(request_id, f"{e.status_code} - {e.detail}")
                return {"status": "failed", "status_code": e.status_code, "detail": e.detail}

    results = await asyncio.gather(*[process_one(item) for item in resumes])

    log(request_id, "Batch processing completed")
    log(request_id, f"Batch results: {json.dumps(results)}")
    return {"request_id": request_id, "results": results}