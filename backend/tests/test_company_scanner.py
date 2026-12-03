from __future__ import annotations

import asyncio
import unittest
import httpx

from backend.sources.company_boards import _greenhouse, _json
from backend.processors.eligibility import assess_vietnam_eligibility, is_relevant_role


class CompanyBoardScannerTests(unittest.TestCase):
    def test_greenhouse_worldquant_job_normalization(self):
        payload = {
            "jobs": [{
                "id": 12345,
                "title": "Senior Backend Engineer",
                "location": {"name": "Hanoi or Ho Chi Minh City, Vietnam"},
                "content": "<p>Build scalable backend systems.</p>",
                "absolute_url": "https://job-boards.greenhouse.io/worldquant/jobs/12345",
                "updated_at": "2026-12-02T10:00:00-05:00",
            }]
        }

        async def run():
            async def handler(request):
                return httpx.Response(200, json=payload, request=request)
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await _greenhouse(client, {
                    "company": "WorldQuant",
                    "board": "worldquant",
                    "careers_url": "https://job-boards.greenhouse.io/worldquant",
                })

        jobs = asyncio.run(run())
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["company"], "WorldQuant")
        self.assertEqual(jobs[0]["title"], "Senior Backend Engineer")
        self.assertIn("job-boards.greenhouse.io/worldquant/jobs/12345", jobs[0]["url"])

        eligible, reason = assess_vietnam_eligibility(jobs[0])
        self.assertTrue(eligible, reason)
        self.assertTrue(is_relevant_role(jobs[0]))

    def test_greenhouse_retry_after_rate_limit(self):
        calls = {"count": 0}

        async def run():
            async def handler(request):
                calls["count"] += 1
                if calls["count"] == 1:
                    return httpx.Response(429, headers={"Retry-After": "0"}, request=request)
                return httpx.Response(200, json={"jobs": []}, request=request)
            async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
                return await _json(client, "https://example.test/jobs")

        result = asyncio.run(run())
        self.assertEqual(result, {"jobs": []})
        self.assertEqual(calls["count"], 2)

    def test_quantitative_developer_is_a_relevant_role(self):
        job = {"title": "Quantitative Developer", "location": "Ho Chi Minh City, Vietnam"}
        self.assertTrue(is_relevant_role(job))
        self.assertTrue(assess_vietnam_eligibility(job)[0])


if __name__ == "__main__":
    unittest.main()
