import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app import models  # noqa: F401
from app.db import Base, build_engine, get_db
from app.main import create_app


@pytest.fixture()
def engine():
    eng = build_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture()
def db_session(engine):
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with testing_session() as session:
        yield session


@pytest.fixture()
def client(engine):
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    app = create_app(session_factory=testing_session)

    def override_get_db():
        session = testing_session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def client_factory(engine):
    def build(llm):
        testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
        app = create_app(llm=llm, session_factory=testing_session)

        def override_get_db():
            session = testing_session()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        return TestClient(app)

    return build


@pytest.fixture()
def writing_client(engine):
    import json

    from tests.scripted_writing_llm import ScriptedWritingLLM

    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    plan = {
        "title": "第一章",
        "summary": "概要",
        "scenes": [
            {
                "title": f"场景{i}",
                "goal": "目标",
                "conflict": "冲突",
                "turn": "转折",
                "pov": "沈砚",
                "location": "客栈",
                "beats": [],
                "estimated_words": 900,
            }
            for i in range(3)
        ],
    }
    critic = {"score": 4.2, "dimensions": {}, "issues": [], "revision_brief": ""}
    continuity = {"ok": True, "issues": []}
    curator = {"summary": "", "items": []}
    llm = ScriptedWritingLLM(
        texts=["沈砚推门。风雪灌进来，灯焰歪了一下。" * 120] * 4,
        jsons=[
            json.dumps(plan, ensure_ascii=False),
            json.dumps(critic, ensure_ascii=False),
            json.dumps(continuity, ensure_ascii=False),
            json.dumps(curator, ensure_ascii=False),
        ]
        * 3,
        delay=0.3,
    )
    app = create_app(writing_llm=llm, session_factory=testing_session)

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def style_client(engine):
    import json

    from tests.scripted_style_llm import ScriptedStyleLLM

    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    observation = {
        "narrative_distance": "第三人称限知",
        "diction": "短词为主",
        "syntax": "短句为主",
        "dialogue": "对白简短",
        "imagery": "雪与灯焰",
        "pacing": "慢场景",
        "rules_do": ["动作先行"],
        "rules_dont": ["少解释"],
        "lexicon": ["雪粒"],
        "banned_phrases": ["嘴角勾起"],
    }
    anonymized = {"snippets": ["甲推门，风雪灌进来。", "乙没有回头。", "灯焰低下去。"]}
    llm = ScriptedStyleLLM(
        texts=["基线正文。" * 100, "风格正文。" * 100] * 4,
        jsons=[
            json.dumps(observation, ensure_ascii=False),
            json.dumps(anonymized, ensure_ascii=False),
        ]
        * 6,
        delay=0.1,
    )
    app = create_app(style_llm=llm, session_factory=testing_session)

    def override_get_db():
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
