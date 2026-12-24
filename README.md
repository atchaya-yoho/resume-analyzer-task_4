#  Task_4 - README and Demo

# ====== Purpose =======
-> I made this project to check if a resume matches a job description.
-> It gives a score, strengths, gaps and suggestions.
-> It is only a helper tool, not a final hiring decision.

# ========= Architecture ==========
Browser -> FastAPI -> Ollama (llama3.2) -> Output file

1. User sends resume + job in /analyze
2. Server checks if resume is too long. If more than 2000 tokens, it gives 413.
3. Then it asks Ollama. If Ollama is slow, it tries again 2 times.
4. If Ollama gives wrong JSON, it gives 502. If it takes too long, it gives 503.
5. If all ok, it gives 200 with score and suggestions.

# ========== Setup ============
=> What I used:
- Python 3.10
- Ollama + llama3.2 model

# ========= run steps =========
-> start the FastAPI application
-> open the API documentation in browser(http://127.0.0.1:8000/docs)
-> check API healthy
-> Then the expected response is showing

# ========= example curl ===========
-> I tested with this one command:
-> curl -X POST http://127.0.0.1:8000/analyze -H "Content-Type: application/json" -d "{\"resume_text\": \"Atchaya, Python, Django, SQL\", \"job_description\": \"Need Python developer\"}"

-> What I got:
{"request_id": "a1b2c3d4", "result": {"match_score": 85, "strengths": ["Python", "Django"], "gaps": ["AWS"], "suggestions": ["Learn AWS basics"]}}

# ========== Failure cases I tested ==========
-> 413 - Resume too long, more than 2000 tokens
-> 422 - Empty resume or job description
-> 502 - Ollama off or invalid JSON from LLM
-> 503 - Timeout, LLM taking too long

# ========== Limitations ===========
-> This tool can be wrong. Score is only an estimate, not 100% correct.
-> It works best for IT jobs in English. Other fields may be less accurate.
-> Very long resumes will be rejected because of token limit.
-> If Ollama is off, API will give 502.
-> Score can change a little if I run the same resume twice, because LLM is not fully deterministic.
-> It does not check if resume is true or fake. It only checks text given.

# ========= Fairness Note ===========
-> I did not use name, age, gender, photo, college name or location to give score.
-> I only used skills and experience mentioned in resume vs job description.
-> I removed personal details from prompt on purpose.
-> Prompt says "Judge only on skills".
-> Human should always take the final hiring decision, not this tool.
-> If anyone feels score is biased, they can check log file with request_id and report it.

# ======== 5-Minute Demo - What I will show ========
1. 0:00 - Intro - what this project does
2. 0:30 - Upload one resume in /docs - Python, Django, SQL
3. 1:30 - Show structured output - score, strengths, gaps, reasoning
4. 3:00 - Show one failure case - very long resume gives 413
5. 4:00 - Show log file - task_output.txt
6. 4:30 - Questions - Can it be wrong? How do you stop bias?

# ========= PR and Submission ==========
-> I opened a Pull Request, got review from trainer, and merged it to main.
-> Submission: Repo link + Merged PR link + Demo to trainer.
## Demo 
Demo video and live walkthrough prepared for Task 4.
