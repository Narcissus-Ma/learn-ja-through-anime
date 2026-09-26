import json
import shutil
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog.models import Anime, Scene
from app.catalog.service import localized
from app.core.database import create_database_engine


@pytest.fixture
def source(tmp_path):
    root = Path(__file__).resolve().parents[2]
    shutil.copytree(root / "e2e/fixtures/legacy-content", tmp_path / "source")
    return tmp_path / "source"


def test_real_content_all_fields_four_locales(source, settings, migrated_config):
    from app.maintenance.importer import import_content, inspect_source
    from app.maintenance.models import ImportManifest

    plan = inspect_source(source)
    assert not plan.errors
    assert plan.report()["counts"] == {"animes": 1, "scenes": 2, "media": 0}
    original = json.loads((source / "index.json").read_text())
    engine = create_database_engine(settings)
    with Session(engine) as session:
        assert import_content(session, settings, plan) == "imported"
        for locale in ("zh-CN", "zh-TW", "en-US", "ja-JP"):
            anime = localized(session, session.get(Anime, "demo"), locale)
            for field in ("title", "summary", "tags"):
                assert anime[field] == original["animes"][0][field][locale]
            assert anime["coverUrl"] == original["animes"][0]["coverUrl"]
            for raw in original["scenes"]:
                row = localized(session, session.get(Scene, raw["id"]), locale, True)
                for field in ("title", "imageAlt", "tags", "episode"):
                    assert row[field] == raw[field][locale]
                for field in ("id", "animeId", "imageUrl", "thumbUrl", "order"):
                    assert row[field] == raw[field]
                assert row["createdAt"] == raw["createdAt"].replace(".000Z", "Z")
                assert (
                    row["description"]
                    == (
                        source
                        / raw["descriptionPathByLocale"][locale].removeprefix("data/")
                    ).read_text()
                )
        manifest = session.scalar(select(ImportManifest))
        assert manifest.original == original
        session.get(Anime, "demo").title = "导入后修改"
        session.commit()
        assert import_content(session, settings, plan) == "noop"
        assert session.get(Anime, "demo").title == "导入后修改"
    engine.dispose()


def test_cli_dry_run_no_database(source, monkeypatch, capsys):
    from app.cli import main

    monkeypatch.setenv("APP_DATA_DIR", "/不存在/目录")
    assert main(["import-content", "--source", str(source), "--dry-run"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert len(result["checksum"]) == 64
    assert result["externalLinks"]


def test_validation_aggregates_errors_and_rejects_escape(source):
    from app.maintenance.importer import inspect_source

    index = json.loads((source / "index.json").read_text())
    index["scenes"][0]["descriptionPathByLocale"] = {"zh-CN": "../secret.md"}
    index["scenes"][1]["animeId"] = "missing"
    index["scenes"].append(index["scenes"][1].copy())
    (source / "index.json").write_text(json.dumps(index))
    plan = inspect_source(source)
    assert len(plan.errors) >= 3


def test_empty_embedded_description_reads_markdown(source):
    from app.maintenance.importer import inspect_source

    index = json.loads((source / "index.json").read_text())
    index["scenes"][0]["description"] = {"zh-CN": "", "ja-JP": "内嵌正文"}
    (source / "index.json").write_text(json.dumps(index))
    plan = inspect_source(source)
    assert not plan.errors
    assert plan.scenes[0]["description"]["zh-CN"].startswith("#")
    assert plan.scenes[0]["description"]["ja-JP"] == "内嵌正文"


def add_local_image(source):
    from PIL import Image

    Image.new("RGB", (4, 3), "red").save(source / "image.png")
    index = json.loads((source / "index.json").read_text())
    index["animes"][0]["coverUrl"] = "data/image.png"
    index["scenes"][0]["description"] = (
        "![图片](data/image.png)\n\n![参考][a]\n\n[a]: data/image.png\n"
    )
    index["animes"][0]["extraLegacyField"] = {"保留": True}
    (source / "index.json").write_text(json.dumps(index))


def test_local_media_and_markdown_are_protected(source, settings, migrated_config):
    from app.maintenance.importer import import_content, inspect_source
    from app.media.models import Media, MediaReference

    add_local_image(source)
    plan = inspect_source(source)
    assert not plan.errors
    assert len(plan.media) == 1
    engine = create_database_engine(settings)
    with Session(engine) as session:
        import_content(session, settings, plan)
        media = session.scalar(select(Media))
        assert session.get(Anime, "demo").cover_media_id == media.id
        assert (
            "/media/" + media.id
            in session.get(Scene, "demo-scene-01").description["zh-CN"]
        )
        assert len(list(session.scalars(select(MediaReference)))) == 5
    engine.dispose()


def test_failure_after_media_publish_rolls_back_everything(
    source, settings, migrated_config, monkeypatch
):
    from app.core.storage import resolve_storage
    from app.maintenance import importer
    from app.media.models import Media

    add_local_image(source)
    plan = importer.inspect_source(source)

    def fail(*args):
        raise RuntimeError("模拟引用写入失败")

    monkeypatch.setattr(importer.references, "replace", fail)
    engine = create_database_engine(settings)
    with Session(engine) as session:
        with pytest.raises(RuntimeError):
            importer.import_content(session, settings, plan)
        assert session.scalar(select(Anime)) is None
        assert session.scalar(select(Media)) is None
        assert list(resolve_storage(settings.data_dir).media_dir.iterdir()) == []
    engine.dispose()


def test_changed_digest_nonempty_catalog_rejected(source, settings, migrated_config):
    from app.core.errors import ApplicationError
    from app.maintenance.importer import import_content, inspect_source

    engine = create_database_engine(settings)
    with Session(engine) as session:
        import_content(session, settings, inspect_source(source))
        with (source / "index.json").open("a") as stream:
            stream.write("\n")
        with pytest.raises(ApplicationError, match="拒绝覆盖"):
            import_content(session, settings, inspect_source(source))
    engine.dispose()


@pytest.mark.parametrize(
    "path",
    ["data/../secret.md", "data/%2e%2e/secret.md", "/etc/passwd", "scenes/file.md"],
)
def test_unsafe_and_nonprefixed_paths_fail(source, path):
    from app.maintenance.importer import inspect_source

    index = json.loads((source / "index.json").read_text())
    index["scenes"][0]["descriptionPathByLocale"] = {"zh-CN": path}
    (source / "index.json").write_text(json.dumps(index))
    assert inspect_source(source).errors


def test_symlink_escape_and_corrupt_image(source, tmp_path):
    from app.maintenance.importer import inspect_source

    add_local_image(source)
    (source / "image.png").unlink()
    outside = tmp_path / "outside.png"
    outside.write_bytes("损坏图片".encode())
    (source / "image.png").symlink_to(outside)
    assert inspect_source(source).errors
    (source / "image.png").unlink()
    (source / "image.png").write_bytes(b"not-an-image")
    assert inspect_source(source).errors


def test_base_url_and_dictionary_order_fallback(source, settings, migrated_config):
    from app.maintenance.importer import import_content, inspect_source

    index = json.loads((source / "index.json").read_text())
    index["animes"][0]["coverUrl"] = "covers/demo.png"
    index["animes"][0]["title"] = {"ja-JP": "最初", "en-US": "second"}
    index["scenes"][0]["description"] = "![图片](covers/demo.png)"
    (source / "index.json").write_text(json.dumps(index))
    assert inspect_source(source).errors
    plan = inspect_source(source, image_base_url="https://example.com/images/")
    assert not plan.errors
    assert "https://example.com/images/covers/demo.png" in plan.links
    assert (
        plan.scenes[0]["description"]["zh-CN"]
        == "![图片](https://example.com/images/covers/demo.png)"
    )
    engine = create_database_engine(settings)
    with Session(engine) as session:
        import_content(session, settings, plan)
        row = session.get(Anime, "demo")
        assert list(row.title) == ["ja-JP", "en-US"]
        assert localized(session, row, "zh-TW")["title"] == "最初"
    engine.dispose()


def test_embedded_text_skips_missing_path_and_preserves_empty_and_spaces(source):
    from app.maintenance.importer import inspect_source

    path = source / "index.json"
    index = json.loads(path.read_text())
    scene = index["scenes"][0]
    scene["description"] = "内嵌正文"
    scene["descriptionPathByLocale"] = {"zh-CN": "data/missing.md"}
    path.write_text(json.dumps(index))
    assert not inspect_source(source).errors
    scene["description"] = {"zh-CN": "", "ja-JP": "   "}
    scene["descriptionPathByLocale"] = {"zh-CN": ""}
    path.write_text(json.dumps(index))
    plan = inspect_source(source)
    assert not plan.errors
    assert plan.scenes[0]["description"]["zh-CN"] == ""
    assert plan.scenes[0]["description"]["ja-JP"] == "   "


def test_absolute_data_image_is_rejected(source):
    from app.maintenance.importer import inspect_source

    add_local_image(source)
    path = source / "index.json"
    index = json.loads(path.read_text())
    index["animes"][0]["coverUrl"] = "/data/image.png"
    path.write_text(json.dumps(index))
    assert inspect_source(source).errors


def test_markdown_rewrite_preserves_code_and_ordinary_links(source):
    from app.maintenance.importer import inspect_source

    add_local_image(source)
    body = (
        "`![代码](data/image.png)`\n\n```md\n![代码块](data/image.png)\n```\n\n"
        '[普通链接](data/image.png)\n\n![图片][图]\n\n[图]: data/image.png "标题"\n'
    )
    path = source / "index.json"
    index = json.loads(path.read_text())
    index["scenes"][0]["description"] = body
    path.write_text(json.dumps(index))
    plan = inspect_source(source)
    assert not plan.errors
    result = plan.scenes[0]["description"]["zh-CN"]
    assert "`![代码](data/image.png)`" in result
    assert "```md\n![代码块](data/image.png)\n```" in result
    assert "[普通链接](data/image.png)" in result
    assert '![图片](import-media:image.png "标题")' in result


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com:99999/a.png",
        "https://user:pass@example.com/a.png",
        "https://example.com/" + "a" * 2050,
    ],
)
def test_invalid_markdown_external_url_is_reported(source, url):
    from app.maintenance.importer import inspect_source

    path = source / "index.json"
    index = json.loads(path.read_text())
    index["scenes"][0]["description"] = f"![图片]({url})"
    path.write_text(json.dumps(index))
    assert inspect_source(source).errors


def test_changed_source_rejected_even_after_catalog_cleared(
    source, settings, migrated_config
):
    from sqlalchemy import delete

    from app.core.errors import ApplicationError
    from app.maintenance.importer import import_content, inspect_source

    engine = create_database_engine(settings)
    with Session(engine) as session:
        import_content(session, settings, inspect_source(source))
        session.execute(delete(Scene))
        session.execute(delete(Anime))
        session.commit()
        with (source / "index.json").open("a") as stream:
            stream.write("\n")
        with pytest.raises(ApplicationError):
            import_content(session, settings, inspect_source(source))
    engine.dispose()


def test_final_media_rewrite_does_not_touch_literal_placeholder(
    source, settings, migrated_config
):
    from app.maintenance.importer import import_content, inspect_source

    add_local_image(source)
    path = source / "index.json"
    index = json.loads(path.read_text())
    index["scenes"][0]["description"] = (
        "`import-media:image.png`\n\n![图片](data/image.png)"
    )
    path.write_text(json.dumps(index))
    engine = create_database_engine(settings)
    with Session(engine) as session:
        import_content(session, settings, inspect_source(source))
        body = session.get(Scene, "demo-scene-01").description["zh-CN"]
        assert body.startswith("`import-media:image.png`")
        assert "![图片](/media/" in body
    engine.dispose()


def test_markdown_escaped_alt_bracket_is_preserved(source):
    from app.maintenance.importer import inspect_source

    add_local_image(source)
    path = source / "index.json"
    index = json.loads(path.read_text())
    index["scenes"][0]["description"] = r"![a\] data/image.png](data/image.png)"
    path.write_text(json.dumps(index))
    plan = inspect_source(source)
    assert not plan.errors
    assert (
        plan.scenes[0]["description"]["zh-CN"]
        == r"![a\] data/image.png](import-media:image.png)"
    )
