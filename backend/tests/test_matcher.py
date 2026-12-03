from __future__ import annotations

import unittest
from backend.processors.matcher import score_job

PROFILE = {
    "experience_years": 7,
    "locations": ["Vietnam remote", "Ho Chi Minh City hybrid"],
    "target_titles": ["Senior Python Backend Engineer", "Senior Backend Engineer", "Senior Software Engineer", "Lead Software Engineer", "AI Backend Engineer"],
    "core_skills": ["Python", "FastAPI", "REST", "microservices", "AWS", "Docker", "SQL", "PostgreSQL", "distributed systems", "event-driven architecture", "system design", "Kafka"],
    "adjacent_skills": ["Django", "Flask", "Lambda", "SQS", "SNS", "RDS", "DynamoDB", "MongoDB", "Kubernetes", "OpenAI API", "Vertex AI", "CI/CD"],
    "preferred_keywords": ["backend", "API", "distributed systems", "AI", "cloud", "event-driven"],
    "excluded_keywords": ["unpaid", "internship", "junior"],
}

class MatcherTests(unittest.TestCase):
    def test_strong_senior_python_backend_role_scores_higher(self):
        strong = {
            "title": "Senior Backend Engineer",
            "description": "Build Python FastAPI REST APIs and microservices on AWS. Design distributed systems, PostgreSQL data models, Kafka event-driven services, Docker deployments and production observability.",
            "location": "Vietnam remote",
            "vietnam_eligible": True,
        }
        weak = {
            "title": "Customer Support Specialist",
            "description": "Help customers with account questions and maintain support documentation.",
            "location": "Vietnam remote",
            "vietnam_eligible": True,
        }
        strong_score = score_job(strong, PROFILE)[0]
        weak_score = score_job(weak, PROFILE)[0]
        self.assertGreater(strong_score, weak_score + 30)

    def test_missing_description_does_not_award_skill_or_responsibility_points(self):
        job = {"title": "Senior Software Engineer", "description": "", "location": "Vietnam remote", "vietnam_eligible": True}
        score, reasons, gaps, breakdown = score_job(job, PROFILE)
        self.assertEqual(breakdown["skills"], 0)
        self.assertEqual(breakdown["responsibilities"], 0)
        self.assertTrue(gaps)
        self.assertLessEqual(score, 45)

    def test_score_breakdown_is_bounded_and_explainable(self):
        job = {"title": "Senior Python Backend Engineer", "description": "Python backend APIs, AWS, Docker, PostgreSQL, distributed systems, event-driven architecture and production reliability.", "location": "Vietnam remote", "vietnam_eligible": True}
        score, reasons, gaps, breakdown = score_job(job, PROFILE)
        self.assertGreaterEqual(score, 0)
        self.assertLessEqual(score, 100)
        self.assertEqual(sum(breakdown.values()), score)
        self.assertIn("responsibilities", breakdown)
        self.assertTrue(reasons)

if __name__ == "__main__":
    unittest.main()
