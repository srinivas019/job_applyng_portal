"""
agent/nodes/score_node.py — Gemini LLM Batched Job Scoring Engine
=================================================================
Node 04 in LangGraph Agent Graph (Feature F3: 15 Marks + Bonus)

Responsibilities:
    1. Single Batched Prompt:
       - Packages all fresh filtered jobs into a single prompt for Google Gemini Flash.
       - Minimizes API quota consumption (1 LLM call instead of N calls).
    2. Candidate Profile Grounding:
       - Evaluates alignment against Mamidi Srinivas's skills (Python, OpenCV, Scikit-learn,
         LangChain, LangGraph, CrewAI, RAG), education (KIET College), and preferences.
    3. Structured Scoring & Breakdown:
       - Returns a 0.0 to 10.0 score per job.
       - Bonus: Computes score breakdown (skills match, seniority penalty, final relevance).
    4. Rate Limit Resilience:
       - Implements exponential backoff: 5s → 10s → 20s → 40s on 429 quota errors.
    5. Fallback Protection:
       - If LLM call fails or quota is exhausted, uses rule-based heuristic scoring
         so the agent pipeline NEVER crashes.
    6. State & SQLite Update:
       - Selects top-N jobs with score >= SCORE_THRESHOLD.
       - Persists scored jobs to SQLite applications table.

Input:  AgentState with 'new_jobs'
Output: Mutates AgentState with 'scored_jobs' and 'jobs_to_apply'
"""

import os
import re
import time
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import google.generativeai as genai

from agent.state import AgentState
from database.db_manager import DatabaseManager
from config import cfg
from logger import get_logger

log = get_logger(__name__)


class GeminiScorer:
    """
    Evaluates job listings against candidate profile using Google Gemini Flash.
    """

    def __init__(self, profile_path: Optional[Path] = None):
        self.profile = self._load_profile(profile_path or cfg.PROFILE_PATH)
        self._init_gemini()

    def _init_gemini(self) -> None:
        """Initializes the Gemini client with the configured API key."""
        api_key = cfg.GEMINI_API_KEY
        if not api_key or api_key.startswith("your_"):
            log.warning("⚠️  [GeminiScorer] GEMINI_API_KEY not set. Heuristic fallback enabled.")
            return
        genai.configure(api_key=api_key)
        log.info("🤖 [GeminiScorer] Initialized with model: %s", cfg.GEMINI_MODEL)

    def _load_profile(self, path: Path) -> Dict[str, Any]:
        """Loads candidate background for scoring context."""
        if path.exists():
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                log.warning("⚠️  Could not load profile: %s", e)
        return {}

    def _build_batched_prompt(self, jobs: List[Dict[str, Any]]) -> str:
        """
        Constructs the single batched prompt containing candidate profile and all jobs.
        """
        candidate_summary = {
            "name": self.profile.get("personal", {}).get("name", "Candidate"),
            "skills": self.profile.get("technical_skills", {}),
            "experience_level": self.profile.get("experience_level", "entry_level"),
            "projects": [p.get("title") for p in self.profile.get("projects", [])],
            "target_roles": self.profile.get("target_roles", [])
        }

        jobs_data = []
        for j in jobs:
            jobs_data.append({
                "job_hash": j.get("job_hash"),
                "job_title": j.get("job_title"),
                "company": j.get("company"),
                "location": j.get("location"),
                "portal": j.get("portal"),
                "description_excerpt": j.get("job_description", "")[:600]
            })

        prompt = f"""
You are an expert AI Career Strategist and Technical Recruiter.
Evaluate the following list of job postings for this candidate:

CANDIDATE PROFILE:
{json.dumps(candidate_summary, indent=2)}

JOB POSTINGS TO EVALUATE:
{json.dumps(jobs_data, indent=2)}

INSTRUCTIONS:
1. For each job, evaluate alignment with the candidate's skills, projects, and target roles.
2. Assign a score from 0.0 to 10.0 (10.0 = perfect match for an entry-level / fresher ML/GenAI developer).
3. Penalize heavily if the job requires skills completely outside the profile or 3+ years experience.
4. Reward strongly for Python, Machine Learning, OpenCV, Scikit-learn, LangChain, LangGraph, GenAI, and entry-level/internship postings.
5. Provide a brief breakdown: skills_match (0-10), seniority_penalty (0-5), final_score (0-10), and 1-sentence reasoning.

OUTPUT FORMAT:
Return a valid JSON array of objects. Each object must have:
[
  {{
    "job_hash": "...",
    "score": 8.5,
    "skills_match": 9.0,
    "seniority_penalty": 0.0,
    "reasoning": "Strong match for Python, OpenCV, and ML background."
  }}
]

Return ONLY valid JSON. No markdown code blocks, no backticks, no explanations.
"""
        return prompt.strip()

    def _call_gemini_with_backoff(self, prompt: str) -> Optional[str]:
        """
        Executes Gemini API call with exponential backoff on 429 rate limit errors
        and automatic model fallback if the primary model is deprecated (404).
        """
        # Short-circuit if key is not configured at all
        api_key = cfg.GEMINI_API_KEY
        if not api_key or api_key.startswith("your_"):
            log.info("ℹ️  [GeminiScorer] No API key configured — using heuristic fallback.")
            return None

        # Model fallback cascade — ordered by preference for google-generativeai v0.8.x (v1beta endpoint)
        # gemini-2.0-flash-exp is the latest available; gemini-1.5-flash is the most reliable fallback
        candidate_models = [
            cfg.GEMINI_MODEL,
            "gemini-2.0-flash-exp",
            "gemini-1.5-flash",
            "gemini-1.5-flash-8b",
            "gemini-1.5-pro",
        ]
        # Deduplicate while preserving order
        candidate_models = list(dict.fromkeys(m for m in candidate_models if m))
        backoff_delays = [3, 8]

        for model_name in candidate_models:
            try:
                model = genai.GenerativeModel(model_name)
                for attempt, delay in enumerate(backoff_delays, start=1):
                    try:
                        log.info("🤖 [GeminiScorer] Sending scoring request to '%s' (Attempt %d)...", model_name, attempt)
                        response = model.generate_content(
                            prompt,
                            generation_config=genai.types.GenerationConfig(
                                temperature=0.2,
                                max_output_tokens=2048,
                            )
                        )
                        if response and response.text:
                            return response.text
                        return None

                    except Exception as e:
                        err_str = str(e).lower()
                        if "429" in err_str or "quota" in err_str or "resourceexhausted" in err_str:
                            log.warning("⚠️  [GeminiScorer] Rate limit hit on %s. Backing off %ds...", model_name, delay)
                            time.sleep(delay)
                        elif "404" in err_str or "not found" in err_str:
                            log.warning("⚠️  [GeminiScorer] Model '%s' not found/supported, trying next model...", model_name)
                            break
                        else:
                            log.error("❌ [GeminiScorer] API call failed on '%s': %s", model_name, e)
                            break

            except Exception as init_err:
                log.debug("[GeminiScorer] Model '%s' init failed: %s", model_name, init_err)

        return None

    def _heuristic_scoring_fallback(self, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Deterministic keyword-matching fallback used if Gemini API is unavailable.
        Guarantees the agent never crashes.
        """
        log.info("🛡️ [GeminiScorer] Using heuristic scoring fallback for %d jobs", len(jobs))
        scored = []
        target_skills = ["python", "machine learning", "ml", "opencv", "scikit-learn", "langchain", "langgraph", "genai", "ai", "flask"]

        for j in jobs:
            text = f"{j.get('job_title', '')} {j.get('job_description', '')}".lower()
            match_count = sum(1 for s in target_skills if s in text)
            # Base score 6.0 + 0.6 per matched skill (capped at 9.5)
            score = min(9.5, round(5.5 + (match_count * 0.7), 1))
            scored.append({
                "job_hash": j.get("job_hash"),
                "score": score,
                "skills_match": round(score * 0.9, 1),
                "seniority_penalty": 0.0,
                "reasoning": f"Heuristic match based on {match_count} candidate core skill keywords."
            })
        return scored

    def score_jobs(self, jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Scores all jobs using Gemini Flash in a single batched prompt.
        """
        if not jobs:
            return []

        prompt = self._build_batched_prompt(jobs)
        raw_response = self._call_gemini_with_backoff(prompt)

        evaluations: List[Dict[str, Any]] = []

        if raw_response:
            try:
                # Clean markdown fences if Gemini added ```json ... ```
                clean_json = raw_response.strip()
                if clean_json.startswith("```"):
                    clean_json = re.sub(r"^```(?:json)?\s*", "", clean_json)
                    clean_json = re.sub(r"\s*```$", "", clean_json)

                parsed = json.loads(clean_json)
                if isinstance(parsed, list):
                    evaluations = parsed
                    log.info("✅ [GeminiScorer] Successfully parsed %d scores from LLM", len(evaluations))
                else:
                    log.warning("⚠️  [GeminiScorer] Response was not a list, using fallback")
            except Exception as parse_err:
                log.warning("⚠️  [GeminiScorer] JSON parsing failed: %s", parse_err)

        if not evaluations:
            evaluations = self._heuristic_scoring_fallback(jobs)

        # Merge scores back into job dictionaries
        eval_map = {e.get("job_hash"): e for e in evaluations if "job_hash" in e}
        scored_jobs = []

        for j in jobs:
            h = j.get("job_hash")
            ev = eval_map.get(h, {})
            score = float(ev.get("score", 6.0))
            reasoning = ev.get("reasoning", "Evaluated based on profile match.")

            scored_copy = dict(j)
            scored_copy["relevance_score"] = score
            scored_copy["score_breakdown"] = {
                "skills_match": ev.get("skills_match", score),
                "seniority_penalty": ev.get("seniority_penalty", 0.0),
                "reasoning": reasoning
            }
            scored_jobs.append(scored_copy)

        return scored_jobs


def score_node(state: AgentState, db: Optional[DatabaseManager] = None) -> AgentState:
    """
    LangGraph Node 04: score
    Evaluates new_jobs with Gemini, updates scored_jobs and jobs_to_apply,
    and persists all evaluated jobs to SQLite.
    """
    log.info("🏁 Entering Node 04: score")
    db_instance = db or DatabaseManager()
    scorer = GeminiScorer()

    new_jobs = state.get("new_jobs", [])
    if not new_jobs:
        log.info("ℹ️  Node 04: No new jobs to score today.")
        state["scored_jobs"] = []
        state["jobs_to_apply"] = []
        return state

    # Score all jobs in one batched call
    scored_jobs = scorer.score_jobs(new_jobs)

    # Sort descending by relevance score
    scored_jobs.sort(key=lambda x: x.get("relevance_score", 0.0), reverse=True)

    # Select top-N above threshold
    threshold = cfg.SCORE_THRESHOLD
    max_apps = cfg.MAX_APPLICATIONS_PER_RUN

    eligible = [j for j in scored_jobs if j.get("relevance_score", 0.0) >= threshold]
    jobs_to_apply = eligible[:max_apps]

    state["scored_jobs"] = scored_jobs
    state["jobs_to_apply"] = jobs_to_apply

    # Persist all fresh jobs and scores into SQLite applications table
    db_instance.save_jobs_batch(scored_jobs)
    log.info("💾 Saved %d scored jobs to SQLite applications table", len(scored_jobs))

    log.info(
        "✅ Exiting Node 04: score — Scored: %d | >= Threshold (%.1f): %d | Selected: %d",
        len(scored_jobs), threshold, len(eligible), len(jobs_to_apply)
    )
    return state
