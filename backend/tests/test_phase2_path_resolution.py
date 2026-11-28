import os
import tempfile
from pathlib import Path
import pytest
from sqlalchemy.engine import make_url

from app.config.settings import Settings, settings
from app.database import sqlite as sqlite_mod
from app.services import document_service


class TestCentralizedPathResolution:
    def test_default_storage_paths_anchor_to_backend_dir(self):
        backend_dir = settings.BACKEND_DIR.resolve()
        assert Path(settings.DATA_DIRECTORY).is_absolute()
        assert Path(settings.UPLOAD_DIRECTORY).is_absolute()
        assert Path(settings.CHROMA_PERSIST_DIRECTORY).is_absolute()
        assert Path(settings.DATA_DIRECTORY).resolve() == (backend_dir / "data").resolve()
        assert Path(settings.UPLOAD_DIRECTORY).resolve() == (backend_dir / "uploads").resolve()
        assert Path(settings.CHROMA_PERSIST_DIRECTORY).resolve() == (backend_dir / "chroma_db").resolve()

    def test_relative_paths_resolved_against_backend_dir(self):
        backend_dir = settings.BACKEND_DIR.resolve()
        custom = Settings(
            DATA_DIRECTORY="./test_data_dir",
            UPLOAD_DIRECTORY="./test_uploads_dir",
            CHROMA_PERSIST_DIRECTORY="./test_chroma_dir"
        )
        assert Path(custom.DATA_DIRECTORY) == (backend_dir / "test_data_dir").resolve()
        assert Path(custom.UPLOAD_DIRECTORY) == (backend_dir / "test_uploads_dir").resolve()
        assert Path(custom.CHROMA_PERSIST_DIRECTORY) == (backend_dir / "test_chroma_dir").resolve()

    def test_explicit_absolute_paths_preserved(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            abs_p = Path(tmp_dir).resolve()
            custom = Settings(
                DATA_DIRECTORY=str(abs_p / "data"),
                UPLOAD_DIRECTORY=str(abs_p / "uploads"),
                CHROMA_PERSIST_DIRECTORY=str(abs_p / "chroma")
            )
            assert Path(custom.DATA_DIRECTORY) == (abs_p / "data").resolve()
            assert Path(custom.UPLOAD_DIRECTORY) == (abs_p / "uploads").resolve()
            assert Path(custom.CHROMA_PERSIST_DIRECTORY) == (abs_p / "chroma").resolve()

    def test_working_directory_independence(self):
        backend_dir = settings.BACKEND_DIR.resolve()
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as foreign_dir:
            try:
                os.chdir(foreign_dir)
                custom = Settings(DATA_DIRECTORY="./isolated_data")
                # Must resolve to backend_dir / isolated_data, NOT foreign_dir / isolated_data
                assert Path(custom.DATA_DIRECTORY) == (backend_dir / "isolated_data").resolve()
                assert Path(custom.DATA_DIRECTORY) != (Path(foreign_dir) / "isolated_data").resolve()
            finally:
                os.chdir(orig_cwd)


class TestSQLitePathResolution:
    def test_sqlite_windows_drive_letter_url(self):
        url = "sqlite+aiosqlite:///C:/ResearchIQ/data/researchiq.db"
        p = sqlite_mod._extract_db_path(url)
        assert p is not None
        assert p.is_absolute()
        assert str(p).startswith("C:")
        # Crucial: must NOT have leading backslash before drive letter
        assert not str(p).startswith("\\C:")
        assert not str(p).startswith("/C:")

    def test_sqlite_posix_absolute_url(self):
        url = "sqlite+aiosqlite:////app/data/researchiq.db"
        p = sqlite_mod._extract_db_path(url)
        assert p is not None
        assert p.is_absolute()
        # On POSIX: /app/data/researchiq.db; on Windows: C:/app/data/researchiq.db (current drive prefix)
        assert p.as_posix().endswith("/app/data/researchiq.db")

    def test_sqlite_relative_url_anchoring(self):
        url = "sqlite+aiosqlite:///./data/test.db"
        p = sqlite_mod._extract_db_path(url)
        assert p is not None
        assert p.is_absolute()
        assert p == (settings.BACKEND_DIR / "data" / "test.db").resolve()

    def test_sqlite_in_memory_url(self):
        url = "sqlite+aiosqlite:///:memory:"
        p = sqlite_mod._extract_db_path(url)
        assert p is None

    @pytest.mark.anyio
    async def test_init_db_in_memory_does_not_create_file(self):
        await sqlite_mod.init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        assert sqlite_mod.is_database_connected()
        sqlite_mod.reset_engine_loop()


class TestDocumentLookupAndSecurity:
    def test_canonical_document_lookup_success(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmp_dir:
            upload_dir = Path(tmp_dir) / "uploads"
            upload_dir.mkdir(parents=True, exist_ok=True)
            test_file = upload_dir / "00000000000000000000000000000001_sample.pdf"
            test_file.write_bytes(b"%PDF-1.4 test content")

            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", str(upload_dir))
            found = document_service.get_verified_document_path("00000000000000000000000000000001_sample.pdf")
            assert found is not None
            assert found == test_file.resolve()

    def test_legacy_document_lookup_fallback(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmp_dir:
            canonical_upload = Path(tmp_dir) / "backend" / "uploads"
            canonical_upload.mkdir(parents=True, exist_ok=True)
            legacy_upload = Path(tmp_dir) / "uploads"
            legacy_upload.mkdir(parents=True, exist_ok=True)

            legacy_file = legacy_upload / "00000000000000000000000000000002_legacy.pdf"
            legacy_file.write_bytes(b"%PDF-1.4 legacy content")

            # Canonical folder does NOT have this file
            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", str(canonical_upload))
            monkeypatch.setattr(settings, "BACKEND_DIR", Path(tmp_dir) / "backend")

            found = document_service.get_verified_document_path("00000000000000000000000000000002_legacy.pdf")
            assert found is not None
            assert found == legacy_file.resolve()

    def test_path_traversal_rejection(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmp_dir:
            upload_dir = Path(tmp_dir) / "uploads"
            upload_dir.mkdir(parents=True, exist_ok=True)
            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", str(upload_dir))

            # Attempt traversal
            assert document_service.get_verified_document_path("../../../etc/passwd") is None
            assert document_service.get_verified_document_path("..\\..\\windows\\win.ini") is None
            assert document_service.get_verified_document_path("") is None
            assert document_service.get_verified_document_path(None) is None

    def test_missing_file_returns_none(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmp_dir:
            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", tmp_dir)
            assert document_service.get_verified_document_path("non_existent_uuid_test.pdf") is None

    @pytest.mark.anyio
    async def test_delete_document_verified_path_success(self, monkeypatch):
        from app.database.sqlite import init_db, close_db, session_scope
        from app.database.models import User, Document as DBMDoc
        from unittest.mock import patch
        from uuid import uuid4

        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        with tempfile.TemporaryDirectory() as tmp_dir:
            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", tmp_dir)
            user_id = uuid4().hex
            doc_id = uuid4().hex
            pdf_name = f"{doc_id}_test.pdf"
            file_on_disk = Path(tmp_dir) / pdf_name
            file_on_disk.write_bytes(b"%PDF-1.4 test deletion content")
            assert file_on_disk.exists()

            async with session_scope() as session:
                user = User(id=user_id, name="Test User", email="del@example.com", password_hash="hash")
                doc = DBMDoc(id=doc_id, user_id=user_id, filename=pdf_name, original_filename="test.pdf", file_size=100)
                session.add(user)
                session.add(doc)

            with patch("app.services.document_service.retriever.delete_document_vectors"):
                await document_service.delete_document(doc_id, user_id)

            assert not file_on_disk.exists(), "Verified file must be deleted on disk"
        await close_db()

    @pytest.mark.anyio
    async def test_delete_document_rejected_path_fails_closed(self, monkeypatch):
        from app.database.sqlite import init_db, close_db, session_scope
        from app.database.models import User, Document as DBMDoc
        from unittest.mock import patch
        from uuid import uuid4

        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        with tempfile.TemporaryDirectory() as tmp_dir:
            monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", tmp_dir)
            user_id = uuid4().hex
            doc_id = uuid4().hex

            async with session_scope() as session:
                user = User(id=user_id, name="Test User", email="del_rej@example.com", password_hash="hash")
                # Filename attempts path traversal
                doc = DBMDoc(id=doc_id, user_id=user_id, filename="../../etc/passwd", original_filename="test.pdf", file_size=100)
                session.add(user)
                session.add(doc)

            with patch("app.services.document_service.retriever.delete_document_vectors"), \
                 patch("os.remove") as mock_remove:
                await document_service.delete_document(doc_id, user_id)
                # Resolver returns None, so os.remove must NEVER be called
                mock_remove.assert_not_called()
        await close_db()

    @pytest.mark.anyio
    async def test_external_symlink_rejected_and_fails_closed(self, monkeypatch):
        """
        Verifies that a symlink pointing outside approved storage is rejected
        by get_verified_document_path() and that delete_document() fails closed,
        preserving the external target file and preventing any unverified deletion.
        """
        from sqlalchemy import select
        from app.database.sqlite import init_db, close_db, session_scope
        from app.database.models import User, Document as DBMDoc
        from unittest.mock import patch
        from uuid import uuid4

        await init_db(custom_url="sqlite+aiosqlite:///:memory:", force_reconnect=True)
        try:
            with tempfile.TemporaryDirectory() as upload_tmp, tempfile.TemporaryDirectory() as outside_tmp:
                monkeypatch.setattr(settings, "UPLOAD_DIRECTORY", upload_tmp)

                # 1. Create external target file outside approved upload directory
                external_target = Path(outside_tmp) / "secret_target.pdf"
                external_content = b"%PDF-1.4 CONFIDENTIAL EXTERNAL DATA"
                external_target.write_bytes(external_content)
                assert external_target.exists()

                # 2. Attempt real physical symlink creation inside approved upload directory
                symlink_file = Path(upload_tmp) / "external_symlink.pdf"
                try:
                    symlink_file.symlink_to(external_target)
                    symlink_supported = True
                except OSError as e:
                    # Narrowly handle only the known Windows unprivileged symlink limitation (WinError 1314)
                    if getattr(e, "winerror", None) == 1314:
                        symlink_supported = False
                    else:
                        raise

                user_id = uuid4().hex
                doc_id = uuid4().hex

                async with session_scope() as session:
                    test_user = User(
                        id=user_id,
                        name="Symlink Audit User",
                        email=f"sym_{user_id[:8]}@example.com",
                        password_hash="test_secret_hash",
                    )
                    test_doc = DBMDoc(
                        id=doc_id,
                        user_id=user_id,
                        filename="external_symlink.pdf",
                        original_filename="secret_target.pdf",
                        file_size=len(external_content),
                    )
                    session.add(test_user)
                    session.add(test_doc)

                if symlink_supported:
                    # Physical symlink branch (Linux, macOS, elevated Windows, or Docker)
                    assert symlink_file.is_symlink()

                    # Test real containment rejection
                    verified_path = document_service.get_verified_document_path("external_symlink.pdf")
                    assert verified_path is None, "Real external symlink must be rejected by get_verified_document_path"

                    with patch("app.services.document_service.retriever.delete_document_vectors"), \
                         patch("os.remove", wraps=os.remove) as spy_remove:
                        await document_service.delete_document(doc_id, user_id)
                        spy_remove.assert_not_called()

                    assert external_target.exists(), "External target was deleted!"
                    assert external_target.read_bytes() == external_content, "External target content was modified!"
                    assert symlink_file.is_symlink(), "Rejected symlink was removed!"

                else:
                    # Windows unprivileged fallback branch:
                    # Step 2a: Test containment rejection independently with selective Path.resolve mock
                    orig_resolve = Path.resolve

                    def safe_resolve(self, *args, **kwargs):
                        if self.name == "external_symlink.pdf":
                            return external_target
                        return orig_resolve(self, *args, **kwargs)

                    with patch.object(Path, "resolve", safe_resolve):
                        resolved = document_service.get_verified_document_path("external_symlink.pdf")
                        assert resolved is None, "Resolver must reject paths whose resolved target escapes containment"

                    # Step 2b: During delete_document(), explicitly make resolver return None and verify fail-closed deletion
                    with patch("app.services.document_service.retriever.delete_document_vectors"), \
                         patch("app.services.document_service.get_verified_document_path", return_value=None) as mock_resolver, \
                         patch("os.remove") as mock_remove:

                        await document_service.delete_document(doc_id, user_id)

                        mock_resolver.assert_called_once_with("external_symlink.pdf")
                        mock_remove.assert_not_called()

                    # Step 2c: Verify external target remains present and content is unchanged
                    assert external_target.exists(), "External target was deleted!"
                    assert external_target.read_bytes() == external_content

                    # Step 2d: Verify no unverified fallback path was constructed or deleted in upload_tmp
                    upload_files = list(Path(upload_tmp).iterdir())
                    assert len(upload_files) == 0, f"Unexpected files created in upload dir: {upload_files}"

                # 3. Verify database document record was cleaned up properly
                async with session_scope() as session:
                    db_doc = (await session.execute(select(DBMDoc).where(DBMDoc.id == doc_id))).scalars().first()
                    assert db_doc is None, "Document record should be deleted from database"

        finally:
            await close_db()

