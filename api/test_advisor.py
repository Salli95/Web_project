"""Offline tests of live-mode contracts. No requests leave the test process."""

import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx
from openai import APITimeoutError
from sqlalchemy.exc import IntegrityError

import ai_service as ai
from config import settings
from db import SessionLocal
from models import CourseEmbedding
from service_error import ServiceError


def output(payload):
    return SimpleNamespace(usage=None, output_text=json.dumps(payload))


class EmbeddingStorageTest(unittest.TestCase):
    def test_empty_array_rejected_by_database(self):
        # Never commit changes to the seeded vector, even if the check regresses.
        with SessionLocal() as db:
            row = db.get(CourseEmbedding, "modern-frontend")
            self.assertIsNotNone(row)
            row.embedding = []
            with self.assertRaises(IntegrityError) as failure:
                db.flush()
            self.assertEqual(
                failure.exception.orig.diag.constraint_name,
                "course_embeddings_embedding_nonempty_check",
            )


class AdvisorTest(unittest.TestCase):
    def setUp(self):
        self.db = SessionLocal()
        self.addCleanup(self.db.close)
        self.user = SimpleNamespace(student_id=None)
        mode = patch.object(settings, "ai_mode", "live")
        mode.start()
        self.addCleanup(mode.stop)
        self.sdk = Mock()
        sdk = patch.object(ai, "client", return_value=self.sdk)
        sdk.start()
        self.addCleanup(sdk.stop)

    def test_retry_and_project_public_fields(self):
        good = {"courseId": "modern-frontend", "reason": "React"}
        call = self.sdk.responses.create
        call.side_effect = [
            output({"recommendations": [good, good]}),
            output({"recommendations": [good]}),
        ]
        result = ai.recommend_courses(self.db, self.user, "interests for testing")
        self.assertEqual(result["recommendations"], [good])
        self.assertEqual(call.call_count, 2)
        args = call.call_args.kwargs
        self.assertEqual(args["timeout"], ai.GENERATION_TIMEOUT)
        self.assertNotIn("interests for testing", args["instructions"])
        for course in json.loads(args["input"][0]["content"])["courses"]:
            self.assertEqual(
                set(course), {"id", "title", "level", "credits", "description"}
            )

    def test_invalid_response(self):
        self.sdk.responses.create.return_value = output(
            {"recommendations": [{"courseId": "missing", "reason": "?"}]}
        )
        with self.assertRaises(ServiceError) as failed:
            ai.recommend_courses(self.db, self.user, "React")
        self.assertEqual(failed.exception.code, "AI_BAD_RESPONSE")
        self.assertEqual(self.sdk.responses.create.call_count, 2)

    def test_provider_error(self):
        from openai import RateLimitError

        response = httpx.Response(
            429, request=httpx.Request("POST", "https://example.test/responses")
        )
        call = self.sdk.responses.create
        call.side_effect = RateLimitError("quota", response=response, body=None)
        with (
            patch.object(ai, "report_provider_error") as report_error,
            self.assertRaises(ServiceError) as failed,
        ):
            ai.recommend_courses(self.db, self.user, "React")
        self.assertEqual(failed.exception.code, "AI_UNAVAILABLE")
        self.assertEqual(report_error.call_args.args[0], "generation")
        call.assert_called_once()

    def test_timeout(self):
        self.sdk.embeddings.create.side_effect = APITimeoutError(
            request=httpx.Request("POST", "https://example.test/embeddings")
        )
        with (
            patch.object(ai, "embedding_client", return_value=self.sdk),
            self.assertRaises(ServiceError) as failed,
        ):
            ai.search_courses(self.db, "React", 5)
        self.assertEqual(failed.exception.code, "AI_UNAVAILABLE")
        self.sdk.embeddings.create.assert_called_once()

    @patch.object(ai, "search_courses")
    def test_sources(self, search):
        search.return_value = []
        self.assertEqual(ai.ask_catalog(self.db, "unrelated")["answer"], ai.EMPTY)
        self.sdk.responses.create.assert_not_called()
        search.return_value = [
            {"courseId": "modern-frontend", "title": "React", "score": 0.9}
        ]
        self.sdk.responses.create.return_value = output(
            {"answer": "React", "courseIds": ["modern-frontend", "missing"]}
        )
        result = ai.ask_catalog(self.db, "React")
        self.assertEqual(result["sources"], search.return_value)
        search.assert_called_with(self.db, "React", 4)

    def test_gemini_embedding_without_usage_and_custom_base_url(self):
        emb_sdk = Mock()
        emb_sdk.embeddings.create.return_value = SimpleNamespace(
            usage=None,
            data=[SimpleNamespace(embedding=[0.25] * settings.embedding_dimensions)],
        )
        with (
            patch.object(settings, "gemini_api_key", "gem-key"),
            patch.object(settings, "gemini_embedding_model", "gemini-embedding-2"),
            patch.object(settings, "openai_base_url", "https://anymodel.org/v1"),
            patch.object(ai, "embedding_client", return_value=emb_sdk),
        ):
            self.assertEqual(ai.embedding_model(), "gemini-embedding-2")
            vector = ai.embed("FastAPI")
            self.assertEqual(len(vector), settings.embedding_dimensions)
            emb_sdk.embeddings.create.assert_called_once_with(
                input="FastAPI",
                model="gemini-embedding-2",
                dimensions=settings.embedding_dimensions,
            )
            self.sdk.responses.create.return_value = output(
                {
                    "recommendations": [
                        {"courseId": "modern-frontend", "reason": "React"}
                    ]
                }
            )
            ai.recommend_courses(self.db, self.user, "React")
            sent = self.sdk.responses.create.call_args.kwargs["input"]
            self.assertGreaterEqual(len(sent), 2)
            self.assertIn("json", sent[1]["content"].lower())


class ClientConfigTest(unittest.TestCase):
    def test_client_builders_use_configured_base_urls(self):
        ai.client.cache_clear()
        ai.embedding_client.cache_clear()
        self.addCleanup(ai.client.cache_clear)
        self.addCleanup(ai.embedding_client.cache_clear)
        with (
            patch.object(settings, "openai_api_key", "sk-test"),
            patch.object(settings, "openai_base_url", "https://anymodel.org/v1"),
            patch.object(settings, "gemini_api_key", "AQ.test"),
            patch.object(ai, "OpenAI") as openai_cls,
        ):
            ai.client()
            ai.embedding_client()
            self.assertEqual(openai_cls.call_count, 2)
            chat_kwargs = openai_cls.call_args_list[0].kwargs
            emb_kwargs = openai_cls.call_args_list[1].kwargs
            self.assertEqual(chat_kwargs["base_url"], "https://anymodel.org/v1")
            self.assertEqual(emb_kwargs["base_url"], ai.GEMINI_OPENAI_BASE_URL)
