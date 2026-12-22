"""Antigravity 项目视图插件单元测试."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "plugins" / "project-view"
sys.path.insert(0, str(PLUGIN_DIR))

import server  # noqa: E402


def create_mock_db(db_path: Path, rows: list[tuple], fts_archived: list[str] | None = None) -> None:
    con = sqlite3.connect(db_path)
    con.execute(
        """
        CREATE TABLE conversation_summaries (
            conversation_id TEXT PRIMARY KEY,
            title TEXT NOT NULL DEFAULT "",
            preview TEXT NOT NULL DEFAULT "",
            step_count INTEGER NOT NULL DEFAULT 0,
            last_modified_time DATETIME NOT NULL,
            workspace_uris TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT "",
            source TEXT NOT NULL DEFAULT "",
            project_id TEXT NOT NULL DEFAULT "",
            agent_name TEXT NOT NULL DEFAULT "",
            parent_conversation_id TEXT NOT NULL DEFAULT "",
            nesting_depth INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    con.executemany(
        """
        INSERT INTO conversation_summaries (
            conversation_id, title, preview, step_count, last_modified_time,
            workspace_uris, status, project_id, parent_conversation_id, nesting_depth
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    con.execute(
        "CREATE TABLE conversations_fts (conversation_id TEXT, archived INTEGER)"
    )
    for cid in fts_archived or []:
        con.execute("INSERT INTO conversations_fts VALUES (?, 1)", (cid,))
    con.commit()
    con.close()


class ProjectViewServerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config_dir = self.root / "config"
        self.ag_dir = self.root / "antigravity"
        self.data_dir = self.root / "data"
        (self.config_dir / "projects").mkdir(parents=True)
        (self.ag_dir / "annotations").mkdir(parents=True)
        self.data_dir.mkdir(parents=True)

        self.p1_id = "11111111-1111-1111-1111-111111111111"
        self.p2_id = "22222222-2222-2222-2222-222222222222"
        self.c1_id = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        self.c2_id = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
        self.c3_id = "cccccccc-cccc-cccc-cccc-cccccccccccc"
        self.sub_id = "dddddddd-dddd-dddd-dddd-dddddddddddd"

        # 项目 1：普通中文目录
        (self.config_dir / "projects" / f"{self.p1_id}.json").write_text(
            json.dumps(
                {
                    "id": self.p1_id,
                    "name": "中文项目",
                    "projectResources": {
                        "resources": [
                            {"folderUri": "file:///g%3A/%E4%B8%AD%E6%96%87%E9%A1%B9%E7%9B%AE"}
                        ]
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        # 项目 2：Git 仓库目录
        (self.config_dir / "projects" / f"{self.p2_id}.json").write_text(
            json.dumps(
                {
                    "id": self.p2_id,
                    "name": "native",
                    "projectResources": {
                        "resources": [
                            {
                                "gitFolder": {
                                    "folderUri": "file:///g%3A/fmis/native",
                                    "defaultBranch": "main",
                                }
                            }
                        ]
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        # 应被过滤的 Sidecar 虚拟项目
        (self.config_dir / "projects" / "sidecar-proj.json").write_text(
            json.dumps(
                {
                    "id": "33333333-3333-3333-3333-333333333333",
                    "name": "swarm/swarm_board",
                    "sidecar": {"sidecarId": "swarm/swarm_board"},
                }
            ),
            encoding="utf-8",
        )

        # 注解覆盖标题（测试中文与转义）
        (self.ag_dir / "annotations" / f"{self.c1_id}.pbtxt").write_text(
            'title:"\\344\\270\\255\\346\\226\\207\\346\\240\\207\\351\\242\\230" last_user_view_time:{seconds:1796110539}',
            encoding="utf-8",
        )

        create_mock_db(
            self.ag_dir / "conversation_summaries.db",
            rows=[
                (
                    self.c1_id,
                    "Old Title",
                    "这是项目一的摘要",
                    12,
                    "2026-12-22 08:02:45.2846327+00:00",
                    '["file:///g%3A/%E4%B8%AD%E6%96%87%E9%A1%B9%E7%9B%AE"]',
                    "CASCADE_RUN_STATUS_RUNNING",
                    self.p1_id,
                    "",
                    0,
                ),
                (
                    self.c2_id,
                    "Path Matched Chat",
                    "通过目录反查归属到 native",
                    5,
                    "2026-12-21 08:00:00+00:00",
                    '["file:///g%3A/fmis/native"]',
                    "CASCADE_RUN_STATUS_IDLE",
                    "",
                    "",
                    0,
                ),
                (
                    self.c3_id,
                    "Standalone Chat",
                    "未归属项目对话",
                    2,
                    "2026-12-20 08:00:00+00:00",
                    "",
                    "CASCADE_RUN_STATUS_IDLE",
                    "outside-of-project",
                    "",
                    0,
                ),
                (
                    self.sub_id,
                    "Subagent Child",
                    "子代理不应显示",
                    1,
                    "2026-12-22 08:05:00+00:00",
                    "",
                    "CASCADE_RUN_STATUS_IDLE",
                    self.p1_id,
                    self.c1_id,
                    1,
                ),
            ],
            fts_archived=[self.c3_id],
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_uri_and_pbtxt_decode(self) -> None:
        self.assertEqual(
            server.uri_to_local_path("file:///g%3A/%E4%B8%AD%E6%96%87%E9%A1%B9%E7%9B%AE"),
            os.path.normpath("g:/中文项目"),
        )
        self.assertEqual(
            server.decode_pbtxt_string(r'\344\270\255\346\226\207 \"OK\"'),
            '中文 "OK"',
        )

    def test_build_snapshot_filters_sidecar_and_subagent(self) -> None:
        with mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": ""}, clear=False):
            snap = server.build_snapshot(self.config_dir, self.ag_dir, self.data_dir)

        self.assertEqual(snap["meta"]["syncMode"], "local")
        proj_ids = {p["id"] for p in snap["projects"]}
        self.assertEqual(proj_ids, {self.p1_id, self.p2_id})

        convs = {c["id"]: c for c in snap["conversations"]}
        self.assertEqual(set(convs.keys()), {self.c1_id, self.c2_id, self.c3_id})
        self.assertEqual(convs[self.c1_id]["title"], "中文标题")
        self.assertEqual(convs[self.c1_id]["runState"], "running")
        self.assertEqual(convs[self.c2_id]["projectId"], self.p2_id)
        self.assertIsNone(convs[self.c3_id]["projectId"])
        self.assertTrue(convs[self.c3_id]["nativeArchived"])

    def test_prefs_sanitize_and_conversation_updates(self) -> None:
        saved = server.save_prefs(
            {
                "layout": "list",
                "showArchived": True,
                "pinnedProjects": [self.p1_id, self.p1_id, ""],
                "sort": {"pinned": "manual", "projects": "name", "recent": "manual"},
                "unknown": "dropped",
            },
            self.data_dir,
        )
        self.assertEqual(saved["layout"], "list")
        self.assertTrue(saved["showArchived"])
        self.assertEqual(saved["pinnedProjects"], [self.p1_id])
        self.assertEqual(saved["sort"]["recent"], "recent")
        self.assertNotIn("unknown", saved)

        with mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": ""}, clear=False):
            snap = server.apply_conversation_update(
                {
                    "conversationId": self.c1_id,
                    "pinned": True,
                    "archived": True,
                    "title": "自定义别名",
                },
                self.config_dir,
                self.ag_dir,
                self.data_dir,
            )
            c1 = next(c for c in snap["conversations"] if c["id"] == self.c1_id)
            self.assertTrue(c1["pinned"])
            self.assertTrue(c1["archived"])
            self.assertEqual(c1["title"], "自定义别名")

            # 清空标题应恢复原生标题
            snap2 = server.apply_conversation_update(
                {"conversationId": self.c1_id, "title": "", "archived": False},
                self.config_dir,
                self.ag_dir,
                self.data_dir,
            )
            c1_after = next(c for c in snap2["conversations"] if c["id"] == self.c1_id)
            self.assertEqual(c1_after["title"], "中文标题")
            self.assertFalse(c1_after["archived"])

        with self.assertRaises(ValueError):
            server.apply_conversation_update(
                {"conversationId": "not-a-guid", "pinned": True},
                self.config_dir,
                self.ag_dir,
                self.data_dir,
            )

    def test_mcp_dispatch_and_html_bundle(self) -> None:
        init_res = server.dispatch("initialize", {"protocolVersion": "2026-01-26"})
        self.assertEqual(init_res["serverInfo"]["name"], "project-view")

        tools_res = server.dispatch("tools/list", {})
        entry = next(t for t in tools_res["tools"] if t["name"] == "project_view")
        self.assertEqual(entry["_meta"]["ui"]["resourceUri"], server.APP_URI)
        entrypoints = entry["_meta"]["com.google.antigravity/ui"]["entrypoints"]
        self.assertTrue(any(ep["type"] == "global" for ep in entrypoints))

        res = server.dispatch("resources/read", {"uri": server.APP_URI})
        html = res["contents"][0]["text"]
        self.assertEqual(res["contents"][0]["mimeType"], server.APP_MIME)
        self.assertNotIn("/*STYLE*/", html)
        self.assertNotIn("/*SCRIPT*/", html)
        self.assertIn("ui/initialize", html)

        with self.assertRaises(LookupError):
            server.dispatch("unknown/method", {})

    def test_win32_input_struct_size_and_uri_roundtrip(self) -> None:
        import ctypes

        expected_size = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(ctypes.sizeof(server._INPUT), expected_size)

        uri = server.local_path_to_uri(r"G:\中文项目\子目录")
        self.assertEqual(uri, "file:///g%3A/%E4%B8%AD%E6%96%87%E9%A1%B9%E7%9B%AE/%E5%AD%90%E7%9B%AE%E5%BD%95")
        self.assertEqual(server.uri_to_local_path(uri), os.path.normpath("g:/中文项目/子目录"))

    def test_jump_plan_unique_and_duplicate(self) -> None:
        convs = [
            {
                "id": self.c1_id,
                "title": "我的别名",
                "nativeTitle": "Unique Native Title",
                "summary": "some summary",
                "nativeArchived": False,
            },
            {
                "id": self.c2_id,
                "title": "Duplicate",
                "nativeTitle": "Same Title",
                "summary": "s1",
                "nativeArchived": False,
            },
            {
                "id": self.c3_id,
                "title": "Duplicate 2",
                "nativeTitle": "Same Title",
                "summary": "s2",
                "nativeArchived": False,
            },
        ]
        # 唯一标题优先取原生标题并自动回车
        plan_unique = server.resolve_jump_plan(self.c1_id, convs)
        self.assertEqual(plan_unique["query"], "Unique Native Title")
        self.assertTrue(plan_unique["autoEntered"])
        self.assertEqual(plan_unique["matchCount"], 1)

        # 重名对话不自动回车
        plan_dup = server.resolve_jump_plan(self.c2_id, convs)
        self.assertEqual(plan_dup["query"], "Same Title")
        self.assertFalse(plan_dup["autoEntered"])
        self.assertEqual(plan_dup["matchCount"], 2)

        with mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": ""}, clear=False), mock.patch.object(
            server, "_trigger_antigravity_jump"
        ) as mocked_jump:
            res = server.jump_to_conversation(self.c1_id, self.config_dir, self.ag_dir, self.data_dir)
            self.assertTrue(res["ok"])
            self.assertEqual(res["query"], "中文标题")
            self.assertTrue(res["autoEntered"])
            mocked_jump.assert_called_once_with("中文标题", auto_enter=True)

    def test_create_folder_and_save_project(self) -> None:
        ws_parent = self.root / "workspaces"
        ws_parent.mkdir()

        created = server.create_local_folder(str(ws_parent), "演示目录")
        new_dir = Path(created["path"])
        self.assertTrue(new_dir.is_dir())

        # 重名、非法名称拦截
        with self.assertRaises(ValueError):
            server.create_local_folder(str(ws_parent), "演示目录")
        for bad in ("..", "a/b", "bad:name", "CON"):
            with self.assertRaises(ValueError):
                server.create_local_folder(str(ws_parent), bad)

        # 模拟一个带 .git 的目录
        git_dir = ws_parent / "demo-git"
        (git_dir / ".git").mkdir(parents=True)
        (git_dir / ".git" / "HEAD").write_text("ref: refs/heads/develop\n", encoding="utf-8")

        with mock.patch.dict(os.environ, {"ANTIGRAVITY_LS_ADDRESS": ""}, clear=False):
            snap = server.save_project_config(
                {"name": "新项目", "roots": [str(git_dir), str(new_dir)]},
                self.config_dir,
                self.ag_dir,
                self.data_dir,
            )
            pid = snap["savedProjectId"]
            self.assertTrue(snap["isNewProject"])
            raw = json.loads((self.config_dir / "projects" / f"{pid}.json").read_text(encoding="utf-8"))
            self.assertEqual(raw["name"], "新项目")
            res_list = raw["projectResources"]["resources"]
            self.assertEqual(res_list[0]["gitFolder"]["defaultBranch"], "develop")
            self.assertIn("folderUri", res_list[1])

            # 往已有项目写自定义字段，再编辑确认无损保留
            raw["permissionGrants"] = {"v2Migrated": True}
            raw["settings"] = {"sandbox": True}
            (self.config_dir / "projects" / f"{pid}.json").write_text(
                json.dumps(raw, ensure_ascii=False), encoding="utf-8"
            )
            snap2 = server.save_project_config(
                {"projectId": pid, "name": "改名后的项目", "roots": [str(new_dir)]},
                self.config_dir,
                self.ag_dir,
                self.data_dir,
            )
            self.assertFalse(snap2["isNewProject"])
            raw2 = json.loads((self.config_dir / "projects" / f"{pid}.json").read_text(encoding="utf-8"))
            self.assertEqual(raw2["name"], "改名后的项目")
            self.assertEqual(raw2["permissionGrants"], {"v2Migrated": True})
            self.assertEqual(raw2["settings"], {"sandbox": True})

            # 禁止修改 Sidecar 虚拟项目
            with self.assertRaises(ValueError):
                server.save_project_config(
                    {"projectId": "33333333-3333-3333-3333-333333333333", "name": "x", "roots": [str(new_dir)]},
                    self.config_dir,
                    self.ag_dir,
                    self.data_dir,
                )


if __name__ == "__main__":
    unittest.main()
