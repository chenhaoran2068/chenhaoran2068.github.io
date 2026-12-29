from __future__ import annotations

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "mkdocs.yml"
DOCS_ROOT = ROOT / "docs"
LOCALIZED_PORTAL_PAGES = (
    "index.md",
    "catalog.md",
    "framework.md",
    "frameworks/index.md",
    "systems/index.md",
    "systems/governed-research-workflow.md",
    "skills/index.md",
    "skills/research-ethics.md",
    "skills/research-paper-reading.md",
    "methods/index.md",
    "methods/clinical-database/index.md",
    "methods/clinical-database/remote-access.md",
    "methods/clinical-database/client-setup.md",
    "methods/clinical-database/troubleshooting.md",
    "user-paths/index.md",
    "user-paths/start-a-study.md",
    "integrations.md",
    "releases.md",
    "governance.md",
    "roadmap.md",
)


def flatten_nav(value: object) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        return [item for item in value for item in flatten_nav(item)]
    if isinstance(value, dict):
        return [item for item in value.values() for item in flatten_nav(item)]
    raise TypeError(f"unsupported nav item: {value!r}")


class SiteNavigationTests(unittest.TestCase):
    def test_every_current_portal_page_has_explicit_english_and_japanese_counterparts(self) -> None:
        for relative_path in LOCALIZED_PORTAL_PAGES:
            source = DOCS_ROOT / relative_path
            self.assertTrue(source.is_file(), relative_path)
            for locale in ("en", "ja"):
                localized = source.with_name(f"{source.stem}.{locale}.md")
                self.assertTrue(
                    localized.is_file(),
                    f"{relative_path} needs an explicit {locale} counterpart",
                )

    def test_i18n_configuration_disables_chinese_fallback_and_exposes_same_page_switching(self) -> None:
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        i18n = next(
            plugin["i18n"]
            for plugin in config["plugins"]
            if isinstance(plugin, dict) and "i18n" in plugin
        )
        self.assertEqual(i18n["docs_structure"], "suffix")
        self.assertFalse(i18n["fallback_to_default"])
        self.assertTrue(i18n["reconfigure_search"])
        self.assertEqual(
            [language["locale"] for language in i18n["languages"]],
            ["zh", "en", "ja"],
        )

        override = (DOCS_ROOT / "overrides" / "main.html").read_text(
            encoding="utf-8"
        )
        for expected in (
            "page.file.alternates",
            "portal-language-switcher",
            "portal-language-switcher-desktop",
            "portal-language-switcher-mobile",
            "'中文'",
            "'EN'",
            "'日本語'",
        ):
            self.assertIn(expected, override)

        self.assertIn('<li class="nav-item portal-language-switcher', override)
        self.assertEqual(
            override.count("language_switcher('portal-language-switcher-desktop')"),
            1,
        )
        self.assertLess(
            override.index("{{ super() }}", override.index("{% block search_button %}")),
            override.index("language_switcher('portal-language-switcher-desktop')"),
        )

        stylesheet = (DOCS_ROOT / "stylesheets" / "portal.css").read_text(
            encoding="utf-8"
        )
        for expected in (
            "@media (min-width: 1200px)",
            "@media (max-width: 1199px)",
            ".portal-language-switcher-desktop",
            ".portal-language-switcher-mobile",
            ".navbar .navbar-collapse.show {\n    display: block !important;",
            ".navbar .portal-language-switcher-mobile {\n    display: flex;",
        ):
            self.assertIn(expected, stylesheet)
        self.assertNotIn(
            ".navbar .ms-md-auto li:not(:first-child)",
            stylesheet,
        )

    def test_localized_start_pages_keep_versions_and_setup_boundaries(self) -> None:
        for locale in ("en", "ja"):
            page = (
                DOCS_ROOT / "user-paths" / f"start-a-study.{locale}.md"
            ).read_text(encoding="utf-8")
            for version in ("v0.6.0", "v1.23.0", "v0.3.0", "v1.1.1", "v0.1.1"):
                self.assertIn(version, page)

        english = (DOCS_ROOT / "user-paths" / "start-a-study.en.md").read_text(
            encoding="utf-8"
        )
        japanese = (DOCS_ROOT / "user-paths" / "start-a-study.ja.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Do not create a real Study", english)
        self.assertIn("実際の Study を作成しない", japanese)

    def test_every_nav_page_exists(self) -> None:
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        for entry in flatten_nav(config["nav"]):
            self.assertTrue((ROOT / "docs" / entry).is_file(), entry)

    def test_global_navigation_is_a_directory_not_a_reading_sequence(self) -> None:
        config = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
        menus = {
            label: entries
            for item in config["nav"]
            if isinstance(item, dict)
            for label, entries in item.items()
        }

        self.assertEqual(
            [label for item in menus["组件与方法"] for label in item],
            ["Framework 总览", "System 总览", "Skills 总览", "Methods 总览"],
        )
        self.assertEqual(
            [label for item in menus["版本与治理"] for label in item],
            ["发布与兼容", "治理边界", "路线图"],
        )
        self.assertEqual(menus["外部集成"], "integrations.md")
        self.assertIsNone(config["edit_uri"])

        override = ROOT / "docs" / "overrides" / "main.html"
        self.assertTrue(override.is_file())
        override_source = override.read_text(encoding="utf-8")
        self.assertIn("block next_prev", override_source)
        self.assertIn("block repo", override_source)

    def test_component_overviews_link_to_current_component_detail_pages(self) -> None:
        framework_overview = (DOCS_ROOT / "frameworks" / "index.md").read_text(
            encoding="utf-8"
        )
        system_overview = (DOCS_ROOT / "systems" / "index.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("用 Framework 搭建一个工作区", framework_overview)
        self.assertIn('href="../framework/"', framework_overview)
        self.assertIn("用 System 组织一类持续工作", system_overview)
        self.assertIn('href="governed-research-workflow/"', system_overview)

    def test_framework_reference_map_marks_every_visible_example_and_its_legend(self) -> None:
        page = (DOCS_ROOT / "framework.md").read_text(encoding="utf-8")
        stylesheet = (DOCS_ROOT / "stylesheets" / "portal.css").read_text(
            encoding="utf-8"
        )

        for expected in (
            "framework-legend-example-word",
            "framework-legend-placeholder-word",
            "framework-legend-category-word",
            'class="framework-tree-note framework-example-note"',
        ):
            self.assertIn(expected, page)

        self.assertIn(
            ".framework-example ~ .framework-example-note::after",
            stylesheet,
        )
        self.assertIn('content: "【示例】"', stylesheet)

    def test_release_page_retains_historical_release_notes_outside_global_navigation(self) -> None:
        page = (DOCS_ROOT / "releases.md").read_text(encoding="utf-8")
        for version in ("v0.5.10", "v0.5.9", "v0.5.8", "v0.5.7", "v0.5.6", "v0.5.5", "v0.5.4", "v0.5.3", "v0.5.2", "v0.5.1", "v0.5.0", "v0.4.2", "v0.4.1", "v0.4.0", "v0.3.0", "v0.2.0", "v0.1.0"):
            self.assertIn(f"RELEASE_NOTES_{version}", page)
            self.assertIn(f">{version}</a>", page)

    def test_skills_overview_uses_task_scenarios_and_lists_engineering_members(self) -> None:
        page = (DOCS_ROOT / "skills" / "index.md").read_text(encoding="utf-8")

        self.assertIn("按手头的任务选择", page)
        self.assertNotIn("两个独立 Skill 与一个 Skill 包", page)
        self.assertNotIn("共同边界", page)
        self.assertIn('class="skills-directory"', page)
        for member in (
            "governed-code-change",
            "governed-database-change",
            "governed-data-ingestion",
            "governed-runtime-operation",
            "audit-governed-delivery",
        ):
            self.assertIn(member, page)

    def test_user_guides_start_from_concrete_tasks(self) -> None:
        index = (DOCS_ROOT / "user-paths" / "index.md").read_text(encoding="utf-8")
        ethics = (DOCS_ROOT / "skills" / "research-ethics.md").read_text(
            encoding="utf-8"
        )
        reading = (DOCS_ROOT / "skills" / "research-paper-reading.md").read_text(
            encoding="utf-8"
        )
        study_start = (DOCS_ROOT / "user-paths" / "start-a-study.md").read_text(
            encoding="utf-8"
        )

        self.assertIn("我现在要做什么？", index)
        for href in (
            'href="start-a-study/"',
            'href="../skills/research-paper-reading/"',
        ):
            self.assertIn(href, index)
        self.assertIn("我想做一个研究", index)
        self.assertNotIn('href="managed-reading-knowledge/"', index)
        self.assertIn("我想准备伦理与备案材料", ethics)
        self.assertIn("适用的研究路线", ethics)
        self.assertIn("复制这段话给 AI", ethics)
        self.assertIn("不要提交、上传或发送材料", ethics)
        self.assertIn("我想读懂一篇论文", reading)
        self.assertIn("开始前需要配置什么", reading)
        self.assertIn("只在当前对话读懂一篇论文", reading)
        self.assertIn("长期保留论文与阅读结果", reading)
        self.assertIn("复制这段话给 AI", reading)
        self.assertIn("阅读模式：[session_only / managed_reading]", reading)
        self.assertIn("PDF、链接、题目、引文", reading)
        self.assertNotIn("managed-reading-knowledge/", reading)
        self.assertIn("只处理这一次点名的论文", reading)
        self.assertIn("来源支撑知识可以提出经验候选", reading)
        self.assertIn("我想做一个研究", study_start)
        self.assertIn("开始研究前需要什么", study_start)
        self.assertIn("Governed Research Workspace Framework v0.6.0", study_start)
        self.assertIn("Governed Research Workflow v1.23.0", study_start)
        self.assertIn("复制这段话给 AI", study_start)
        self.assertIn("在我接受新研究的路线建议前", study_start)
        self.assertIn("人机交互模式", study_start)
        self.assertIn("AI 自主模式", study_start)
        self.assertIn('href="../../systems/governed-research-workflow/"', study_start)

    def test_secondary_pages_keep_current_integration_and_release_positions(self) -> None:
        integrations = (DOCS_ROOT / "integrations.md").read_text(encoding="utf-8")
        releases = (DOCS_ROOT / "releases.md").read_text(encoding="utf-8")
        governance = (DOCS_ROOT / "governance.md").read_text(encoding="utf-8")
        roadmap = (DOCS_ROOT / "roadmap.md").read_text(encoding="utf-8")

        self.assertIn("Zotero", integrations)
        self.assertIn("目前不宣称已支持", integrations)
        self.assertNotIn("PostgreSQL", integrations)
        for version in ("v0.6.0", "v1.23.0", "v0.3.0", "v1.1.1", "v0.1.1"):
            self.assertIn(version, releases)
        self.assertIn("网站只是组件入口", governance)
        self.assertIn("尚未承诺的方向", roadmap)

    def test_clinical_database_method_and_remote_access_guides_are_complete_and_deidentified(self) -> None:
        relative_pages = (
            "methods/clinical-database/index.md",
            "methods/clinical-database/remote-access.md",
            "methods/clinical-database/client-setup.md",
            "methods/clinical-database/troubleshooting.md",
        )
        pages_by_locale: dict[str, str] = {}
        for locale in ("zh", "en", "ja"):
            content = []
            for relative_path in relative_pages:
                source = DOCS_ROOT / relative_path
                path = source if locale == "zh" else source.with_name(
                    f"{source.stem}.{locale}.md"
                )
                content.append(path.read_text(encoding="utf-8"))
            pages_by_locale[locale] = "\n".join(content)

        page = pages_by_locale["zh"]
        config = CONFIG.read_text(encoding="utf-8")
        javascript = (
            DOCS_ROOT / "javascripts" / "database-access-guide.js"
        ).read_text(encoding="utf-8")

        for expected in (
            "Tailscale 私有网络",
            "Clinical Database",
            "申请远端只读访问",
            "自行建设和维护一套临床数据库",
            "本页导航",
            "先确认这些信息",
            "设备可以先准备到哪一步",
            "不需要提供普通网络 IP",
            "当前已验证的实施方式需要 Tailscale IPv4",
            "tailscale ip -4",
            "不要默认把完整输出贴进申请",
            "复制后补全这段申请",
            "我申请从远端电脑只读访问临床数据库",
            "申请会进入哪种状态",
            "可以准备个人只读访问",
            "申请信息还不完整",
            "当前条件尚未满足",
            "当前请求不能批准",
            "拿到完整资料后再配置",
            "Windows PowerShell",
            "macOS shell",
            "&lt;server-magicdns-name&gt;",
            "&lt;postgresql-port&gt;",
            "&lt;database-name&gt;",
            "&lt;read-only-user&gt;",
            "&lt;path-to-root-ca.crt&gt;",
            "verify-full",
            "PGREQUIREAUTH",
            "scram-sha-256",
            "PGCHANNELBINDING",
            "PGCONNECT_TIMEOUT",
            "current_database()",
            "current_user",
            "transaction_read_only",
            "pg_stat_ssl",
            "has_schema_privilege",
            "has_table_privilege",
            "BEGIN READ ONLY",
            "probe_absent",
            "快速检查清单",
            "连接成功判定标准",
            "IMP-DB-002",
        ):
            self.assertIn(expected, page)

        for official_domain in (
            "https://www.postgresql.org/",
            "https://tailscale.com/",
            "https://dbeaver.com/",
            "https://dbeaver.io/",
        ):
            self.assertIn(official_domain, page)

        self.assertNotIn("PGPASSWORD =", page)
        self.assertNotRegex(page, r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
        self.assertIn("javascripts/database-access-guide.js", config)
        self.assertIn("navigator.clipboard.writeText", javascript)
        self.assertIn('role="tab"', page)

        cross_language_requirements = (
            "Clinical Database",
            "Tailscale",
            "PostgreSQL",
            "Windows",
            "macOS",
            "DBeaver",
            "verify-full",
            "PGREQUIREAUTH",
            "scram-sha-256",
            "PGCHANNELBINDING",
            "PGCONNECT_TIMEOUT",
            "current_database()",
            "current_user",
            "transaction_read_only",
            "pg_stat_ssl",
            "has_schema_privilege",
            "has_table_privilege",
            "BEGIN READ ONLY",
            "probe_absent",
            "IMP-DB-002",
            'role="tab"',
            'role="tabpanel"',
            "data-copy",
        )
        official_prefixes = (
            "https://www.postgresql.org/",
            "https://tailscale.com/",
            "https://dbeaver.com/",
            "https://dbeaver.io/",
            "https://github.com/chenhaoran2068/Clinical_Database",
        )
        for locale, localized_page in pages_by_locale.items():
            for expected in cross_language_requirements:
                self.assertIn(expected, localized_page, locale)
            for client_panel in (
                "client-windows-dbeaver-panel",
                "client-windows-psql-panel",
                "client-macos-dbeaver-panel",
                "client-macos-psql-panel",
            ):
                self.assertIn(client_panel, localized_page, locale)
            self.assertEqual(
                localized_page.count('id="client-windows-dbeaver-panel"'),
                1,
                locale,
            )
            self.assertEqual(
                localized_page.count('id="client-windows-psql-panel"'),
                1,
                locale,
            )
            self.assertEqual(
                localized_page.count('id="client-macos-dbeaver-panel"'),
                1,
                locale,
            )
            self.assertEqual(
                localized_page.count('id="client-macos-psql-panel"'),
                1,
                locale,
            )
            for url in re.findall(r'https://[^\s"<)]+', localized_page):
                self.assertTrue(url.startswith(official_prefixes), f"{locale}: {url}")

        integrations = (DOCS_ROOT / "integrations.md").read_text(encoding="utf-8")
        methods = (DOCS_ROOT / "methods" / "index.md").read_text(encoding="utf-8")
        catalog = (DOCS_ROOT / "catalog.md").read_text(encoding="utf-8")
        self.assertNotIn("postgresql-remote-read-only", integrations)
        self.assertIn('href="clinical-database/"', methods)
        self.assertIn('href="../methods/clinical-database/"', catalog)

    def test_markdown_relative_links_resolve(self) -> None:
        for page in (ROOT / "docs").rglob("*.md"):
            for target in re.findall(r"\[[^\]]+\]\(([^)#]+)", page.read_text(encoding="utf-8")):
                if "://" in target or target.startswith("mailto:"):
                    continue
                self.assertTrue(
                    (page.parent / target).resolve().is_file(),
                    f"{page.relative_to(ROOT)} has unresolved link: {target}",
                )

    def test_raw_html_anchors_do_not_link_to_markdown_source_files(self) -> None:
        class AnchorCollector(HTMLParser):
            def __init__(self) -> None:
                super().__init__()
                self.hrefs: list[str] = []

            def handle_starttag(
                self, tag: str, attrs: list[tuple[str, str | None]]
            ) -> None:
                if tag != "a":
                    return
                for name, value in attrs:
                    if name == "href" and value is not None:
                        self.hrefs.append(value)

        for page in (ROOT / "docs").rglob("*.md"):
            collector = AnchorCollector()
            collector.feed(page.read_text(encoding="utf-8"))
            for href in collector.hrefs:
                if "://" in href or href.startswith("mailto:"):
                    continue
                self.assertFalse(
                    href.split("#", 1)[0].split("?", 1)[0].endswith(".md"),
                    f"{page.relative_to(ROOT)} raw HTML anchor links to Markdown source: {href}",
                )

    def test_new_raw_html_component_links_resolve_from_published_pages(self) -> None:
        expected = {
            "docs/index.md": {
                "catalog/",
            },
            "docs/catalog.md": {
                "../framework/",
                "../systems/governed-research-workflow/",
                "../skills/research-ethics/",
                "../skills/research-paper-reading/",
            },
        }
        for relative_path, expected_hrefs in expected.items():
            page = ROOT / relative_path
            content = page.read_text(encoding="utf-8")
            hrefs = set(re.findall(r'<a[^>]+href="([^"]+)"', content))
            self.assertTrue(
                expected_hrefs <= hrefs,
                f"{relative_path} must use published-page relative paths",
            )

    def test_deep_skill_pages_keep_their_task_instructions_with_the_component(self) -> None:
        ethics = (DOCS_ROOT / "skills" / "research-ethics.md").read_text(
            encoding="utf-8"
        )
        reading = (DOCS_ROOT / "skills" / "research-paper-reading.md").read_text(
            encoding="utf-8"
        )
        self.assertNotIn("ethics-preparation/", ethics)
        self.assertIn("复制这段话给 AI", ethics)
        self.assertIn("复制这段话给 AI", reading)

    def test_homepage_exposes_the_study_layout_under_instances(self) -> None:
        homepage = (DOCS_ROOT / "index.md").read_text(encoding="utf-8")

        self.assertIn('data-map-key="instances"', homepage)
        self.assertIn('data-map-key="study-layout"', homepage)
        self.assertIn("00_state/", homepage)
        self.assertIn("06_data/", homepage)
        self.assertIn("12_archive/", homepage)
        self.assertNotIn("00_state/ … 12_archive/", homepage)
        self.assertIn(
            "systems/governed-research-workflow/#study-layout-title", homepage
        )

    def test_homepage_introduces_component_value_before_component_terms(self) -> None:
        homepage = (DOCS_ROOT / "index.md").read_text(encoding="utf-8")

        self.assertIn("公开组件目录", homepage)
        self.assertIn("这里会介绍一系列 Framework、System、Skills 等内容。", homepage)
        self.assertIn("大家可以下载、配置这些材料。", homepage)
        self.assertIn("可以有效管理各种材料的存放，并合理推进研究。", homepage)
        self.assertIn('class="portal-lead home-intro-lead"', homepage)
        self.assertEqual(homepage.count("<p>大家可以下载、配置这些材料。</p>"), 1)
        self.assertIn("Framework、System 和 Skills 是什么？", homepage)
        self.assertIn(
            "配套使用这些 Framework、System 和 Skills，可以得到什么？",
            homepage,
        )
        self.assertIn("一次配置当前公开核心组件", homepage)
        self.assertIn("Governed Research Workspace Framework v0.6.0", homepage)
        self.assertIn("Governed Research Workflow v1.23.0", homepage)
        self.assertIn("research-paper-reading v0.3.0", homepage)
        self.assertIn("research-ethics v1.1.1", homepage)
        self.assertIn("Governed Engineering v0.1.1", homepage)
        self.assertIn("不要创建实际 Study", homepage)
        for expected in (
            "跨项目可复用的模板",
            "一篇论文的阅读档案",
            "可复用的方法包",
            "MIMIC-IV、TCGA",
            "governed-research-workflow、research-paper-reading",
        ):
            self.assertIn(expected, homepage)
        self.assertNotIn("门户用于了解结构和定位入口", homepage)

    def test_system_workflow_page_exposes_the_results_first_work_sequence(self) -> None:
        page = (DOCS_ROOT / "systems" / "governed-research-workflow.md").read_text(
            encoding="utf-8"
        )

        for expected in (
            "完成结果与手稿",
            "开始条件：已有受控运行和结果包。",
            "01 完成 Results",
            "02 完成其余手稿与提交材料",
            "03 进入联合审查",
            "先安排主要、次要、敏感性和探索性结果分别放在哪里",
            "从 Results 整体到小节、段落、句子和主张，再到图表和证据",
            "Results 定下来后，Methods 回到方案和实际执行记录",
            "stagePrecondition.hidden = !entry.precondition;",
        ):
            self.assertIn(expected, page)

        self.assertNotIn('examplesTitle: "Results 逐层完成"', page)
        self.assertIn(
            'window.matchMedia("(max-width: 760px)").matches',
            page,
        )
        self.assertIn(
            '(stageInspector || stageTitle).scrollIntoView({ block: "start", behavior: "auto" })',
            page,
        )
        self.assertIn("const stageInspector = document.querySelector", page)
        self.assertIn(
            'window.scrollBy({ top: currentTop - stickyTop, behavior: "auto" })',
            page,
        )
        self.assertIn("如果已经清楚自己的研究问题", page)
        self.assertIn("如果尚不清楚自己的研究问题", page)
        self.assertIn("stageNextRow.hidden = !entry.next;", page)
        self.assertIn("按研究类型查看要确定什么", page)
        self.assertIn("system-route-guide-group", page)

    def test_system_route_inspector_stays_compact_in_the_two_column_layout(self) -> None:
        stylesheet = (DOCS_ROOT / "stylesheets" / "portal.css").read_text(
            encoding="utf-8"
        )

        inspector_rule = re.search(
            r"\.system-inspector,\s*\.system-route-inspector\s*\{(?P<body>.*?)\n\}",
            stylesheet,
            re.DOTALL,
        )
        self.assertIsNotNone(inspector_rule)
        self.assertIn("align-self: start;", inspector_rule.group("body"))
        self.assertIn("position: sticky;", inspector_rule.group("body"))

    def test_system_route_decision_titles_are_not_forced_into_a_narrow_column(self) -> None:
        stylesheet = (DOCS_ROOT / "stylesheets" / "portal.css").read_text(
            encoding="utf-8"
        )

        decision_text_rule = re.search(
            r"\.system-route-decision span\s*\{(?P<body>.*?)\n\}",
            stylesheet,
            re.DOTALL,
        )
        decision_title_rule = re.search(
            r"\.system-route-decision b\s*\{(?P<body>.*?)\n\}",
            stylesheet,
            re.DOTALL,
        )

        self.assertIsNotNone(decision_text_rule)
        self.assertIsNotNone(decision_title_rule)
        self.assertIn("display: block;", decision_text_rule.group("body"))
        self.assertNotIn("grid-template-columns", decision_text_rule.group("body"))
        self.assertIn("display: block;", decision_title_rule.group("body"))

    def test_localized_system_pages_expose_the_interactive_stage_route(self) -> None:
        config = CONFIG.read_text(encoding="utf-8")
        self.assertIn("javascripts/system-route-interactive.js", config)

        for locale in ("en", "ja"):
            page = (
                DOCS_ROOT / "systems" / f"governed-research-workflow.{locale}.md"
            ).read_text(encoding="utf-8")
            self.assertIn("data-system-route-interactive", page)
            self.assertIn("data-system-flow", page)
            self.assertIn("id=\"system-route-data\"", page)
            self.assertEqual(page.count("data-stage-key="), 11)
            self.assertIn("research-ethics", page)
            self.assertIn("governed-engineering", page)
            self.assertIn('id="stage-inspector-guides"', page)
            self.assertIn('"guidesTitle"', page)

    def test_invocation_setup_in_both_prompts_and_system(self) -> None:
        for suffix in ("", ".en", ".ja"):
            with self.subTest(suffix=suffix):
                system = (DOCS_ROOT / f"systems/governed-research-workflow{suffix}.md").read_text(encoding="utf-8")
                self.assertEqual(system.count('id="invocation-title"'), 1)
                for resource in ("references/invocation-setup.md", "assets/AGENTS.research.template.md"):
                    self.assertIn(f"blob/v1.23.0/{resource}", system)
                for key, path in (("home", "index"), ("study", "user-paths/start-a-study")):
                    source = (DOCS_ROOT / f"{path}{suffix}.md").read_text(encoding="utf-8")
                    self.assertIn("data-setup-copy", source)
                    prompt = source.split(f'<pre class="{key}-setup-prompt" data-copy><code>', 1)[1].split("</code>", 1)[0]
                    for term in ("Governed Research Workflow v1.23.0", "AGENTS.md",
                                 "$governed-research-workflow", "references/invocation-setup.md",
                                 "assets/AGENTS.research.template.md"):
                        self.assertEqual(prompt.count(term), 1)
                    for alternatives in (("不要重复安装", "Do not install a second copy", "再インストールせず"),
                                         ("手动", "manual", "手動"), ("全局", "global", "全体"),
                                         ("备份", "back up", "バックアップ"), ("未验证", "unverified", "未検証")):
                        self.assertIn(alternatives[("", ".en", ".ja").index(suffix)], prompt)

    def test_prediction_view_extends_the_existing_route_in_each_language(self) -> None:
        keys = {str(stage) for stage in range(1, 12)} | {"key-part"}
        for suffix in ("", ".en", ".ja"):
            with self.subTest(suffix=suffix):
                source = DOCS_ROOT / "systems" / f"governed-research-workflow{suffix}.md"
                page = source.read_text(encoding="utf-8")
                self.assertEqual(page.count('id="prediction-view-data"'), 1)
                self.assertEqual(page.count('data-view="general"'), 1)
                self.assertEqual(page.count('data-view="prediction"'), 1)
                raw = page.split('id="prediction-view-data">', 1)[1].split("</script>", 1)[0]
                data = json.loads(raw)
                self.assertTrue(data["label"].strip())
                self.assertEqual(set(data["stages"]), keys)
                self.assertTrue(all(value.strip() for value in data["stages"].values()))
                self.assertIn("TRIPOD+AI", raw)
                self.assertIn("PROBAST+AI", raw)
                self.assertIn(
                    "https://github.com/chenhaoran2068/governed-research-workflow/"
                    "blob/v1.23.0/assets/clinical-prediction-worksheet.md",
                    page,
                )
                self.assertNotRegex(data["label"], r"候选预览|Preview|プレビュー")

    def test_translations_link_to_shared_release_history_and_layout(self) -> None:
        versions = {note.stem for note in (DOCS_ROOT / "release").glob("RELEASE_NOTES_*.md")}
        for suffix, prefix in (("", "../"), (".en", "../../"), (".ja", "../../")):
            with self.subTest(suffix=suffix):
                history = (DOCS_ROOT / f"releases{suffix}.md").read_text(encoding="utf-8")
                for name in versions:
                    self.assertIn(f'href="{prefix}release/{name}/"', history)
                system = DOCS_ROOT / "systems" / f"governed-research-workflow{suffix}.md"
                self.assertEqual(system.read_text(encoding="utf-8").count('id="study-layout-title"'), 1)

    def test_localized_system_pages_describe_v1_18_capabilities(self) -> None:
        pages = []
        for locale in ("zh", "en", "ja"):
            name = "governed-research-workflow.md" if locale == "zh" else f"governed-research-workflow.{locale}.md"
            page = (DOCS_ROOT / "systems" / name).read_text(encoding="utf-8")
            pages.append(page)
            self.assertIn("v1.23.0", page)
            self.assertIn('id="study-root-naming-title"', page)
            self.assertIn("Research&lt;number&gt;-&lt;lowercase-hyphenated-slug&gt;", page)
            self.assertIn("study_status_snapshot.json", page)
            self.assertIn("queued", page)
            self.assertIn("active", page)
            self.assertIn("paused", page)
            self.assertIn("stopped", page)
            self.assertIn("archived", page)
            self.assertIn('id="paper-repository-title"', page)
        self.assertEqual([page.count('class="component-section"') for page in pages], [7, 7, 7])

    def test_localized_homepages_and_clinical_database_pages_keep_layout_parity(self) -> None:
        homepages = []
        for locale in ("zh", "en", "ja"):
            path = DOCS_ROOT / ("index.md" if locale == "zh" else f"index.{locale}.md")
            homepages.append(path.read_text(encoding="utf-8"))

        self.assertEqual([page.count("<details") for page in homepages], [6, 6, 6])
        for page in homepages:
            self.assertIn("Clinical_Database/", page)
            self.assertIn("00_state/", page)
            self.assertIn("12_archive/", page)

        for relative_path, expected in (
            ("methods/clinical-database/index.md", (32, 25)),
            ("methods/clinical-database/remote-access.md", (4, 0)),
            ("methods/clinical-database/client-setup.md", (9, 2)),
            ("methods/clinical-database/troubleshooting.md", (5, 0)),
        ):
            source = DOCS_ROOT / relative_path
            versions = [source, source.with_name(f"{source.stem}.en.md"), source.with_name(f"{source.stem}.ja.md")]
            for path in versions:
                page = path.read_text(encoding="utf-8")
                self.assertEqual(page.count("<section"), expected[0], path.name)
                self.assertEqual(page.count('role="tab"'), expected[1], path.name)

        troubleshooting = DOCS_ROOT / "methods" / "clinical-database" / "troubleshooting.md"
        for path in (troubleshooting, troubleshooting.with_name("troubleshooting.en.md"), troubleshooting.with_name("troubleshooting.ja.md")):
            self.assertEqual(path.read_text(encoding="utf-8").count("<details"), 11, path.name)

        clinical_pages = "\n".join(
            path.read_text(encoding="utf-8")
            for path in (DOCS_ROOT / "methods" / "clinical-database").glob("*.md")
        )
        self.assertNotIn("CREATE TEMP TABLE", clinical_pages)
        self.assertNotIn("pg_temp.<approved", clinical_pages)

    def test_research_ethics_page_matches_the_stage_five_preparation_chain(self) -> None:
        page = (DOCS_ROOT / "skills" / "research-ethics.md").read_text(
            encoding="utf-8"
        )

        for expected in (
            "它对应 Research System 的第 05 阶段",
            "我想准备伦理与备案材料",
            "从研究计划书到可提交材料",
            "完成研究计划书",
            "准备科学性论证",
            "核对并生成伦理、登记准备稿",
            "按机构与平台流程办理",
            "一个明确的 Study",
            "actual_submission",
            "test_public",
            "03_protocol/derived/ethics_preparation/&lt;package_id&gt;/",
            "02_registry/compliance/",
            "等待对应专门模块后再处理",
            "适用的研究路线",
            "不要提交、上传或发送材料",
        ):
            self.assertIn(expected, page)

        self.assertNotIn("准备，不推进", page)
        self.assertNotIn("不产生批准事实", page)
        self.assertNotIn("查看正式规则", page)

    def test_research_paper_reading_page_exposes_the_actual_reading_and_closeout_flow(self) -> None:
        page = (DOCS_ROOT / "skills" / "research-paper-reading.md").read_text(
            encoding="utf-8"
        )

        for expected in (
            "请带我读这篇论文",
            "full_close_reading",
            "structured_close_reading",
            "focused_reading",
            "先弄清整篇研究最后得出什么结论",
            "再按节理解文章",
            "再按段理解每一节",
            "最后读关键句",
            "再逐项读图、表和补充材料",
            "作者的主张，不把它直接当成已经被证明的事实",
            "决定要不要留下什么",
            "知识—经验派生候选",
            "Knowledge/&lt;service-id&gt;/",
            "只处理这一次点名的论文",
            "来源支撑知识可以提出经验候选",
            "<code>&lt;Study&gt;/04_knowledge/</code>",
            "普通 <code>session_only</code> 阅读不需要这些配置",
            "不会扫描工作区",
        ):
            self.assertIn(expected, page)

        self.assertNotIn("不自动保存或提升", page)
        self.assertNotIn("查看这个版本的正式说明", page)


if __name__ == "__main__":
    unittest.main()
