import json
from unittest.mock import Mock, patch

from django.test import TestCase
from django.urls import reverse

from .models import ProfileDecision, ProviderOutcome, Report, User
from .ollama import CISCO_MODEL, QWEN_MODEL
from .providers import ProviderResult


class AuditFlowTests(TestCase):
    def setUp(self):
        self.ollama_connection = self.enterContext(patch("audits.ollama.HTTPConnection"))
        self.ollama_connection.return_value.request.side_effect = ConnectionRefusedError

    def register(self, username, password="12345678"):
        return self.client.post(reverse("audits:register"), {
            "username": username,
            "display_name": "Fictional Auditor",
            "password1": password,
            "password2": password,
        })

    def sign_in(self, username):
        response = self.client.post(reverse("audits:login"), {
            "username": username, "password": "12345678",
        })
        self.assertRedirects(response, reverse("audits:home"))

    def run_check(self, **extra_fields):
        response = self.client.post(reverse("audits:check"), {
            "username": "river", "email": "river@example.org",
            "report_name": "Privacy check", "description": "Fictional audit",
            **extra_fields,
        })
        self.assertEqual(response.status_code, 302)
        return response.url

    def test_registration_and_protected_dashboard(self):
        dashboard = reverse("audits:check")
        login = reverse("audits:login")
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")
        self.assertRedirects(self.client.get(reverse("audits:home")), f"{login}?next=/")
        self.assertContains(self.register("short", "1234567"), "at least 8 characters")
        self.assertRedirects(self.register("first", "Fictional!9"), reverse("audits:login"))
        self.assertContains(self.register("first"), "already exists")
        self.assertRedirects(self.register("second"), reverse("audits:login"))
        self.assertRedirects(self.register("third"), reverse("audits:login"))
        self.assertEqual(User.objects.filter(display_name="Fictional Auditor").count(), 3)
        self.assertFalse(User.objects.filter(username="short").exists())
        self.sign_in("second")
        self.assertContains(self.client.get(reverse("audits:home")), "Welcome Fictional Auditor")
        response = self.client.get(dashboard)
        self.assertContains(response, "Run check")
        self.assertNotContains(response, 'name="mode"')
        self.assertContains(response, reverse("audits:reports"))
        self.assertRedirects(self.client.post(reverse("audits:logout")), reverse("audits:login"))
        self.assertRedirects(self.client.get(dashboard), f"{login}?next={dashboard}")

    @patch("audits.services.live_results")
    def test_reports_comparisons_and_decisions_are_private(self, live_results):
        self.register("first")
        self.register("second")
        self.sign_in("first")
        source = ProviderOutcome.Source
        status = ProviderOutcome.Status
        url = "https://profiles.example.org/river"
        profile = {"id": url, "name": "Example Profiles"}
        new_profile = {"id": "https://portfolio.example.org/river", "name": "Example Portfolio"}
        new_breach = {"id": "example-shop", "name": "Example Shop"}
        shared_profile = ProviderResult(source.WHATSMYNAME, status.SUCCESS, [profile])
        live_results.side_effect = [
            [
                ProviderResult(source.SHERLOCK, status.SUCCESS, [profile]),
                shared_profile,
                ProviderResult(source.XPOSEDORNOT, status.SUCCESS, []),
            ],
            [
                ProviderResult(source.SHERLOCK, status.SUCCESS, [profile, new_profile]),
                shared_profile,
                ProviderResult(source.XPOSEDORNOT, status.SUCCESS, [new_breach]),
            ],
            [shared_profile],
        ]
        first_url = self.run_check()
        first = Report.objects.get()
        self.assertContains(self.client.get(first_url), "Sherlock, WhatsMyName")
        decision_url = reverse("audits:decision", args=[first.pk])
        self.assertEqual(self.client.post(decision_url, {
            "profile_url": "https://unrelated.example.org/", "choice": "mine",
        }).status_code, 404)
        self.assertRedirects(self.client.post(decision_url, {
            "profile_url": url, "choice": "mine",
        }), first_url)
        second_url = self.run_check()
        second = self.client.get(second_url)
        self.assertContains(second, '<span class="badge">New</span>', count=2)
        self.assertContains(second, "Example Portfolio")
        self.assertContains(second, "Example Shop")
        self.assertContains(second, '<option value="mine" selected>Mine</option>')
        listing = self.client.get(reverse("audits:reports"))
        self.assertContains(listing, "Fictional audit", count=2)
        self.assertContains(listing, "<time", count=2)
        self.assertContains(listing, f'<a href="{first_url}">Privacy check</a>', count=1, html=True)
        self.assertContains(listing, f'<a href="{second_url}">Privacy check</a>', count=1, html=True)

        self.client.post(reverse("audits:logout"))
        self.sign_in("second")
        self.assertNotContains(self.client.get(reverse("audits:reports")), "Privacy check")
        self.assertEqual(self.client.get(first_url).status_code, 404)
        self.assertEqual(self.client.get(second_url).status_code, 404)
        self.assertEqual(self.client.post(decision_url, {
            "profile_url": url, "choice": "not_mine",
        }).status_code, 404)
        own_report = self.client.get(self.run_check())
        self.assertNotContains(own_report, '<span class="badge">New</span>')
        self.assertContains(own_report, '<option value="undecided" selected>Undecided</option>')
        self.assertEqual(ProfileDecision.objects.get().choice, ProfileDecision.Choice.MINE)

    def test_failed_source_preserves_last_success_including_empty(self):
        self.register("first")
        self.sign_in("first")
        source = ProviderOutcome.Source
        status = ProviderOutcome.Status
        sherlock = ProviderResult(source.SHERLOCK, status.SUCCESS, [
            {"id": "https://profiles.example.org/river", "name": "Example Profiles"},
        ])
        with patch("audits.services.live_results", return_value=[
            sherlock, ProviderResult(source.XPOSEDORNOT, status.SUCCESS, []),
        ]):
            self.assertContains(self.client.get(self.run_check()), "No breaches found")

        with patch("audits.services.live_results", return_value=[
            sherlock, ProviderResult(source.XPOSEDORNOT, status.UNAVAILABLE, []),
        ]):
            failed = self.client.get(self.run_check())
        self.assertContains(failed, "Email check unavailable")
        self.assertContains(failed, "Example Profiles")
        self.assertContains(failed, "Run the audit again later to retry incomplete checks.")
        self.assertNotContains(failed, "Prioritized by Cisco Foundation-Sec")

        new_breach = {"id": "example-shop", "name": "Example Shop"}
        with patch("audits.services.live_results", return_value=[
            sherlock, ProviderResult(source.XPOSEDORNOT, status.SUCCESS, [new_breach]),
        ]):
            recovered = self.client.get(self.run_check())
        self.assertContains(recovered, "Example Shop")
        email_outcome = recovered.context["email_outcome"]
        self.assertTrue(all(finding["is_new"] for finding in email_outcome.findings))

    def test_live_report_isolates_demo_history_and_keeps_partial_findings(self):
        self.register("first")
        self.sign_in("first")
        source = ProviderOutcome.Source
        status = ProviderOutcome.Status
        demo = Report.objects.create(
            owner=User.objects.get(username="first"), mode=Report.Mode.OFFLINE,
            name="Demo report", description="Previously saved sample report",
            checked_username="river", checked_email="river@example.org",
        )
        demo.outcomes.create(source=source.SHERLOCK, status=status.SUCCESS, findings=[])
        demo.outcomes.create(source=source.XPOSEDORNOT, status=status.SUCCESS, findings=[])
        self.assertContains(self.client.get(reverse("audits:report", args=[demo.pk])), "Offline demo findings")
        profile = {"id": "https://gitlab.com/river", "name": "GitLab"}
        sherlock = ProviderResult(source.SHERLOCK, status.SUCCESS, [profile])
        whatsmyname = ProviderResult(source.WHATSMYNAME, status.SUCCESS, [profile])
        first_breach = {"id": "fictional", "name": "Fictional breach", "year": "2025", "exposed": []}
        email = ProviderResult(source.XPOSEDORNOT, status.SUCCESS, [first_breach])
        with patch("audits.services.live_results", return_value=[sherlock, whatsmyname, email]) as lookup:
            first = self.client.get(self.run_check(mode=Report.Mode.OFFLINE))
        lookup.assert_called_once_with("river", "river@example.org")
        self.assertEqual(first.context["report"].mode, Report.Mode.LIVE)
        self.assertNotContains(first, '<span class="badge">New</span>')
        self.assertContains(first, "Sherlock, WhatsMyName")

        new_profile = {"id": "https://steamcommunity.com/id/river", "name": "Steam"}
        music_profile = {"id": "https://bandcamp.com/river", "name": "Bandcamp"}
        partial = ProviderResult(source.SHERLOCK, status.PARTIAL, [new_profile])
        music_results = ProviderResult(source.WHATSMYNAME, status.SUCCESS, [profile, music_profile])
        failure = ProviderResult(source.XPOSEDORNOT, status.UNAVAILABLE, [])
        with patch("audits.services.live_results", return_value=[partial, music_results, failure]):
            second = self.client.get(self.run_check())
        self.assertContains(second, "Sherlock could only check some sites")
        self.assertContains(second, "Email check unavailable")
        self.assertContains(second, '<a href="https://steamcommunity.com/id/river">Steam</a>', html=True)
        self.assertContains(second, '<a href="https://bandcamp.com/river">Bandcamp</a>', html=True)
        decision_url = reverse("audits:decision", args=[second.context["report"].pk])
        self.assertRedirects(self.client.post(decision_url, {
            "profile_url": new_profile["id"], "choice": "mine",
        }), second.wsgi_request.path)

        recovered_profiles = ProviderResult(source.SHERLOCK, status.SUCCESS, [profile, new_profile])
        new_breach = {"id": "new", "name": "New breach", "date": "2026-03-05", "exposed": ["Email addresses"]}
        recovered_email = ProviderResult(source.XPOSEDORNOT, status.SUCCESS, [first_breach, new_breach])
        with patch("audits.services.live_results", return_value=[recovered_profiles, whatsmyname, recovered_email]):
            third = self.client.get(self.run_check())
        self.assertContains(third, "New breach, 2026-03-05")
        self.assertContains(third, '<span class="badge">New</span>', count=2)
        self.assertContains(third, '<option value="mine" selected>Mine</option>')

    @patch("audits.services.live_results")
    def test_invalid_live_username_never_calls_providers(self, live_results):
        self.register("first")
        self.sign_in("first")
        response = self.client.post(reverse("audits:check"), {
            "username": "../river", "email": "river@example.org",
            "report_name": "Privacy check", "description": "Fictional audit",
        })
        self.assertContains(response, "Begin with a letter")
        live_results.assert_not_called()
        self.ollama_connection.assert_not_called()
        self.assertFalse(Report.objects.exists())

    @patch("audits.services.live_results")
    def test_ollama_receives_only_sanitized_data_and_saves_ranked_advice(self, live_results):
        self.register("first")
        self.sign_in("first")
        source = ProviderOutcome.Source
        status = ProviderOutcome.Status
        profile = {"id": "https://profiles.example.org/river", "name": "Example Profiles"}
        live_results.return_value = [
            ProviderResult(source.SHERLOCK, status.SUCCESS, [profile]),
            ProviderResult(source.WHATSMYNAME, status.SUCCESS, [profile]),
            ProviderResult(source.XPOSEDORNOT, status.SUCCESS, [
                {"id": "shop", "name": "Example Shop", "exposed": ["Passwords", "private label"]},
            ]),
        ]
        order = [
            "watch_for_phishing", "change_exposed_passwords", "review_profile_leads",
            "enable_two_factor_authentication",
        ]
        connection = self.ollama_connection.return_value
        connection.request.side_effect = None
        def make_response(result):
            response = Mock(status=200)
            response.read.return_value = json.dumps({"done": True, "response": json.dumps(result)}).encode()
            return response

        with patch.object(connection, "getresponse") as getresponse:
            getresponse.return_value.__enter__.side_effect = [
                make_response({"action": "run_audit"}), make_response({"order": order}),
            ]
            report_url = self.run_check()

        live_results.assert_called_once_with("river", "river@example.org")
        requests = [json.loads(call.args[2]) for call in connection.request.call_args_list]
        self.assertEqual([request["model"] for request in requests], [QWEN_MODEL, CISCO_MODEL])
        self.assertIn('"profile_count": 1', requests[1]["prompt"])
        self.assertIn('"exposure_categories": ["passwords"]', requests[1]["prompt"])
        sent_data = json.dumps(requests)
        for private_value in ("river", "Example Shop", "private label", "Fictional audit"):
            self.assertNotIn(private_value, sent_data)
        self.assertEqual(Report.objects.get().advice_order, order)
        for _ in range(2):
            report = self.client.get(report_url)
            self.assertContains(report, "Prioritized by Cisco Foundation-Sec")
            self.assertTrue(report.context["advice"][0].startswith("Be cautious"))
        self.assertEqual(connection.request.call_count, 2)

        with patch.object(connection, "getresponse") as getresponse:
            getresponse.return_value.__enter__.side_effect = [
                make_response({"action": "unapproved"}), make_response({"order": ["unapproved"]}),
            ]
            fallback = self.client.get(self.run_check())

        self.assertNotContains(fallback, "Prioritized by Cisco Foundation-Sec")
        self.assertContains(fallback, "Example Shop")
        self.assertTrue(fallback.context["advice"][0].startswith("If a breach exposed"))


class HomeTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create(username="owner", display_name="Avery")
        self.other = User.objects.create(username="other")
        self.home_url = reverse("audits:home")
        self.client.force_login(self.owner)

    def create_report(self, name, **fields):
        return Report.objects.create(
            owner=fields.pop("owner", self.owner), name=name,
            description=fields.pop("description", "Fictional audit"),
            checked_username="river", checked_email="river@example.org", **fields,
        )

    def test_home_shows_only_six_most_recent_owned_reports(self):
        oldest = self.create_report("Older review", pinned=True)
        recent = [self.create_report(f"Review {index}") for index in range(6)]
        private = self.create_report("Another account's report", owner=self.other)

        response = self.client.get(self.home_url)
        self.assertContains(response, "Welcome Avery")
        self.assertEqual(list(response.context["reports"]), recent[::-1])
        self.assertNotContains(response, oldest.name)
        self.assertNotContains(response, private.name)
        self.assertContains(response, reverse("audits:report", args=[recent[-1].pk]))

    def test_search_matches_only_owned_report_names_across_all_history(self):
        match = self.create_report("January Privacy Audit")
        for index in range(6):
            self.create_report(f"Review {index}", description="Privacy")
        self.create_report("Private Privacy Audit", owner=self.other)

        response = self.client.get(self.home_url, {"q": "  pRiVaCy  "})
        self.assertEqual(list(response.context["reports"]), [match])
        self.assertContains(response, "Search results")
        self.assertContains(response, reverse("audits:report", args=[match.pk]))
        self.assertContains(
            self.client.get(self.home_url, {"q": "river@example.org"}),
            "No reports match that name.",
        )


class ReportActionsTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create(username="owner")
        self.other_user = User.objects.create(username="other")
        self.client.force_login(self.owner)
        self.reports_url = reverse("audits:reports")
        self.older = self.create_report("Older report")
        self.newer = self.create_report("Newer report")

    def create_report(self, name):
        return Report.objects.create(
            owner=self.owner, name=name, description="Fictional audit",
            checked_username="river", checked_email="river@example.org",
        )

    def test_pin_persists_and_changes_report_order(self):
        pin_url = reverse("audits:pin_report", args=[self.older.pk])
        self.assertEqual(self.client.get(pin_url).status_code, 405)
        self.assertEqual(self.client.post(pin_url, {"pinned": "invalid"}).status_code, 400)
        initial = self.client.get(self.reports_url)
        self.assertEqual(list(initial.context["reports"]), [self.newer, self.older])
        self.assertContains(initial, 'aria-label="Pin Older report"')

        for _ in range(2):
            self.assertRedirects(self.client.post(pin_url, {"pinned": "true"}), self.reports_url)
        pinned = self.client.get(self.reports_url)
        self.assertEqual(list(pinned.context["reports"]), [self.older, self.newer])
        self.assertContains(pinned, 'aria-label="Unpin Older report"')

        self.assertRedirects(self.client.post(pin_url, {"pinned": "false"}), self.reports_url)
        self.assertEqual(list(self.client.get(self.reports_url).context["reports"]), [self.newer, self.older])

    def test_delete_requires_owner_and_post_and_preserves_profile_decisions(self):
        pin_url = reverse("audits:pin_report", args=[self.newer.pk])
        delete_url = reverse("audits:delete_report", args=[self.newer.pk])
        report_url = reverse("audits:report", args=[self.newer.pk])
        outcome = self.newer.outcomes.create(
            source=ProviderOutcome.Source.SHERLOCK, status=ProviderOutcome.Status.SUCCESS,
        )
        decision = ProfileDecision.objects.create(
            owner=self.owner, checked_username="river", profile_url="https://github.com/river",
            choice=ProfileDecision.Choice.MINE,
        )

        self.client.force_login(self.other_user)
        self.assertEqual(self.client.post(pin_url, {"pinned": "true"}).status_code, 404)
        self.assertEqual(self.client.get(delete_url).status_code, 404)
        self.assertEqual(self.client.post(delete_url).status_code, 404)

        self.client.force_login(self.owner)
        self.assertContains(self.client.get(delete_url), "Delete report?")
        self.assertTrue(Report.objects.filter(pk=self.newer.pk, pinned=False).exists())
        self.assertRedirects(self.client.post(delete_url), self.reports_url)
        self.assertEqual(self.client.get(report_url).status_code, 404)
        self.assertNotContains(self.client.get(self.reports_url), self.newer.name)
        self.assertFalse(ProviderOutcome.objects.filter(pk=outcome.pk).exists())
        self.assertTrue(ProfileDecision.objects.filter(pk=decision.pk).exists())
        self.assertTrue(Report.objects.filter(pk=self.older.pk).exists())
