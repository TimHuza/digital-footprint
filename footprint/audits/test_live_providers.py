import io
import json
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.test import SimpleTestCase

from .live_providers import WMN_RULES, live_results, parse_sherlock_csv, sherlock, whatsmyname, xposedornot
from .models import ProviderOutcome


Source = ProviderOutcome.Source
Status = ProviderOutcome.Status
EMAIL = "river+demo@example.org"
CSV_HEADER = "username,name,url_main,url_user,exists,http_status,response_time_s\n"


class ProviderTests(SimpleTestCase):
    @patch("audits.live_providers.http_get")
    def test_xposedornot_normalizes_breaches_and_encodes_address(self, get):
        get.return_value = (200, json.dumps({
            "ExposedBreaches": {"breaches_details": [{
                "breach": "Fictional Forum", "xposed_date": "2024-03-02",
                "xposed_data": "Email addresses;Passwords;Passwords",
            }]},
        }))
        result = xposedornot(EMAIL)
        self.assertEqual(result.status, Status.SUCCESS)
        self.assertEqual(result.findings, [{
            "id": "fictional forum", "name": "Fictional Forum", "date": "2024-03-02",
            "exposed": ["Email addresses", "Passwords"],
        }])
        self.assertEqual(parse_qs(urlsplit(get.call_args.args[0]).query), {"email": [EMAIL]})

    @patch("audits.live_providers.sherlock")
    @patch("audits.live_providers.whatsmyname")
    @patch("audits.live_providers.http_get")
    def test_xposedornot_distinguishes_empty_from_provider_failures(self, get, wmn, sherlock_check):
        cases = [
            ((200, '{"ExposedBreaches":null,"BreachesSummary":{"site":""}}'), Status.SUCCESS),
            ((200, "invalid JSON"), Status.UNAVAILABLE),
            ((200, '{"ExposedBreaches":{"breaches_details":[]}}'), Status.UNAVAILABLE),
            ((429, "{}"), Status.UNAVAILABLE),
            (TimeoutError("example timeout"), Status.UNAVAILABLE),
        ]
        for outcome, status in cases:
            with self.subTest(outcome=outcome):
                get.reset_mock(side_effect=True)
                if isinstance(outcome, Exception):
                    get.side_effect = outcome
                else:
                    get.return_value = outcome
                _, _, result = live_results("river", EMAIL)
                self.assertEqual(result.source, Source.XPOSEDORNOT)
                self.assertEqual(result.status, status)
                self.assertEqual(result.findings, [])

    @patch("audits.live_providers.http_get")
    def test_whatsmyname_keeps_matches_when_another_site_fails(self, get):
        rules = {
            rule["name"]: rule for rule in WMN_RULES if rule["name"] in {"GitLab", "Gitea", "Bandcamp"}
        }
        self.assertEqual(set(rules), {"GitLab", "Gitea", "Bandcamp"})
        responses = {
            "gitlab.com": (200, '[{"id": 1, "extra": []}]'),
            "gitea.com": (429, "{}"),
            "bandcamp.com": (200, "<title>River collection | Bandcamp</title>"),
        }
        get.side_effect = lambda url, **kwargs: responses[urlsplit(url).hostname]
        with patch("audits.live_providers.WMN_RULES", list(rules.values())):
            result = whatsmyname("River")
            self.assertEqual(result.status, Status.PARTIAL)
            self.assertCountEqual(result.findings, [
                {"id": "https://gitlab.com/river", "name": "GitLab"},
                {"id": "https://bandcamp.com/River", "name": "Bandcamp"},
            ])

            responses.update({
                "gitlab.com": (200, "[]"),
                "gitea.com": (404, '{"message": "user redirect does not exist"}'),
                "bandcamp.com": (404, rules["Bandcamp"]["m_string"]),
            })
            no_match = whatsmyname("River")
            self.assertEqual(no_match.status, Status.SUCCESS)
            self.assertEqual(no_match.findings, [])

    @patch("audits.live_providers.subprocess.run")
    def test_sherlock_reads_csv_and_keeps_results_when_one_site_times_out(self, run):
        def write_output(command, *, cwd, **kwargs):
            self.assertIn("--print-all", command)
            self.assertNotIn("--site", command)
            self.assertEqual(command[-2:], ["--", "River"])
            (Path(cwd) / "River.csv").write_text(
                CSV_HEADER +
                "River,GitHub,https://github.com/,https://www.github.com/River/,Claimed,200,0.1\n"
                "River,Twitch,https://www.twitch.tv/,https://www.twitch.tv/River,Claimed,200,0.1\n"
                "River,Steam,https://steamcommunity.com/,https://steamcommunity.com/id/River,Claimed,200,0.1\n"
                "River,GitLab,https://gitlab.com/,https://gitlab.com/River,Unknown,?,\n",
                encoding="utf-8",
            )

        run.side_effect = write_output
        result = sherlock("River")
        self.assertEqual(result.status, Status.PARTIAL)
        self.assertEqual(result.findings, [
            {"id": "https://github.com/river", "name": "GitHub"},
            {"id": "https://www.twitch.tv/River", "name": "Twitch"},
            {"id": "https://steamcommunity.com/id/River", "name": "Steam"},
        ])

        blocked = parse_sherlock_csv(io.StringIO(
            CSV_HEADER +
            "River,GitHub,https://github.com/,https://www.github.com/River,Available,429,0.1\n"
            "River,GitLab,https://gitlab.com/,https://gitlab.com/River,Claimed,503,0.1\n"
        ), "River")
        self.assertEqual(blocked.status, Status.UNAVAILABLE)
        self.assertEqual(blocked.findings, [])
