from django.test import TestCase
from rest_framework.test import APIClient

from .models import Invitation, Job, Skill, User, UserSkill
from .services import rank_candidates, refine_job


def make_user(username, role, skills=(), completed=0):
    user = User.objects.create_user(username=username, email=f"{username}@x.local",
                                    password="demo12345", role=role,
                                    completed_jobs=completed, hourly_rate=20)
    for name in skills:
        skill, _ = Skill.objects.get_or_create(name=name)
        UserSkill.objects.create(user=user, skill=skill, level=4)
    return user


class FlexFlowFlowTests(TestCase):
    def setUp(self):
        self.api = APIClient()
        self.client_user = make_user("client1", User.Role.CLIENT)
        self.veteran = make_user("vet", User.Role.FREELANCER, ["React", "JavaScript"], 20)
        self.newcomer = make_user("new", User.Role.FREELANCER, ["React", "JavaScript"], 0)
        self.irrelevant = make_user("chef", User.Role.FREELANCER, ["SEO"], 0)
        self.job = Job.objects.create(client=self.client_user, title="React app",
                                      description="Build it", budget=400)
        for name in ["React", "JavaScript"]:
            self.job.skills.add(Skill.objects.get_or_create(name=name)[0])

    def auth(self, user):
        self.api.force_authenticate(user=user)

    def test_ranking_includes_newcomer_excludes_irrelevant(self):
        names = [f.username for f, _ in rank_candidates(self.job)]
        self.assertIn("new", names)
        self.assertIn("vet", names)
        self.assertNotIn("chef", names)

    def test_fallback_refine_without_api_key(self):
        result = refine_job("Website", "need a react website for my shop fast")
        self.assertIn("React", result["skills"])
        self.assertTrue(result["refined"])

    def test_first_to_accept_revokes_others_and_escrow_releases(self):
        self.auth(self.client_user)
        resp = self.api.post(f"/api/jobs/{self.job.id}/invite/",
                             {"freelancer_ids": [self.veteran.id, self.newcomer.id]},
                             format="json")
        self.assertEqual(resp.status_code, 200)
        inv_new = Invitation.objects.get(job=self.job, freelancer=self.newcomer)
        self.auth(self.newcomer)
        resp = self.api.post(f"/api/invitations/{inv_new.id}/respond/",
                             {"action": "accept"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(Invitation.objects.get(
            job=self.job, freelancer=self.veteran).status, "REVOKED")
        resp = self.api.post(f"/api/jobs/{self.job.id}/submit/",
                             {"message": "Done, see link", "link": "https://example.com"},
                             format="json")
        self.assertEqual(resp.status_code, 201)
        self.auth(self.client_user)
        resp = self.api.post(f"/api/jobs/{self.job.id}/review/",
                             {"action": "approve"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.newcomer.refresh_from_db()
        self.assertEqual(float(self.newcomer.wallet_balance), 400)
        self.assertEqual(self.newcomer.completed_jobs, 1)
        resp = self.api.post(f"/api/jobs/{self.job.id}/rate/",
                             {"rating": 5, "comment": "Great work"}, format="json")
        self.assertEqual(resp.status_code, 201)

    def test_role_permissions(self):
        self.auth(self.veteran)
        resp = self.api.post("/api/jobs/", {"title": "x", "description": "y"}, format="json")
        self.assertEqual(resp.status_code, 403)

    def test_saved_jobs_and_profile(self):
        self.auth(self.newcomer)
        resp = self.api.post(f"/api/jobs/{self.job.id}/save/")
        self.assertTrue(resp.data["is_saved"])
        resp = self.api.get("/api/jobs/?scope=saved")
        self.assertEqual(len(resp.data), 1)
        resp = self.api.post(f"/api/jobs/{self.job.id}/save/")
        self.assertFalse(resp.data["is_saved"])
        resp = self.api.get(f"/api/talent/{self.veteran.id}/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("portfolio", resp.data)
        self.assertIn("reviews", resp.data)

    def test_alias_and_related_skill_matching(self):
        from .services import canonical, score_freelancer
        self.assertEqual(canonical("JS"), "javascript")
        self.assertEqual(canonical("ReactJS"), "react")
        # Veteran has React; a JavaScript job should still credit related skill.
        js, _ = Skill.objects.get_or_create(name="JavaScript")
        self.job.skills.set([js])
        result = score_freelancer(self.job, self.veteran)
        self.assertGreater(result["skill_match"], 0)

    def test_interest_flow(self):
        self.auth(self.newcomer)
        resp = self.api.post(f"/api/jobs/{self.job.id}/interest/",
                             {"message": "I built two React dashboards, happy to help."},
                             format="json")
        self.assertEqual(resp.status_code, 201)
        interest_id = resp.data["id"]
        self.auth(self.client_user)
        resp = self.api.post(f"/api/interests/{interest_id}/respond/",
                             {"action": "accept"}, format="json")
        self.assertEqual(resp.data["status"], "ACCEPTED")
        self.assertTrue(Invitation.objects.filter(
            job=self.job, freelancer=self.newcomer).exists())

    def test_milestone_saved_search_and_skill_test(self):
        self.auth(self.newcomer)
        resp = self.api.post("/api/saved-searches/", {"query": "React"}, format="json")
        self.assertEqual(resp.status_code, 201)
        resp = self.api.post("/api/skill-test/", {"skill": "React", "answers": [0, 1, 1]},
                             format="json")
        self.assertTrue(resp.data["verified"])
        self.auth(self.client_user)
        resp = self.api.post(f"/api/jobs/{self.job.id}/milestones/",
                             {"title": "First half", "amount": "100"}, format="json")
        self.assertEqual(resp.status_code, 201)
        milestone_id = resp.data["id"]
        # Assign freelancer then release
        self.job.freelancer = self.newcomer
        self.job.save()
        resp = self.api.post(f"/api/milestones/{milestone_id}/release/")
        self.assertEqual(resp.data["status"], "RELEASED")
        self.newcomer.refresh_from_db()
        self.assertEqual(float(self.newcomer.wallet_balance), 100)

    def test_service_order_and_sandbox_payment(self):
        from .models import ServicePackage
        service = ServicePackage.objects.create(
            freelancer=self.veteran, title="I will build a React site",
            tiers=[{"name": "Basic", "price": 150, "days": 5, "revisions": 2},
                   {"name": "Standard", "price": 300, "days": 7, "revisions": 3}])
        self.auth(self.client_user)
        resp = self.api.post(f"/api/services/{service.id}/order/",
                             {"tier": "Standard", "requirements": "Shop site"},
                             format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["status"], "ACTIVE")
        self.assertEqual(float(resp.data["budget"]), 300)
        resp = self.api.post("/api/payments/checkout/",
                             {"amount": "500", "method": "bkash", "phone": "01712345678"}, format="json")
        tran_id = resp.data["tran_id"]
        resp = self.api.post("/api/payments/confirm/",
                             {"tran_id": tran_id, "result": "success"}, format="json")
        self.assertEqual(resp.data["status"], "PAID")
        self.client_user.refresh_from_db()
        self.assertTrue(self.client_user.payment_verified)

    def test_hourly_consultation_dispute(self):
        self.job.freelancer = self.newcomer
        self.job.contract_type = "HOURLY"
        self.job.hourly_rate = 20
        self.job.status = "ACTIVE"
        self.job.save()
        self.auth(self.newcomer)
        resp = self.api.post(f"/api/jobs/{self.job.id}/time/",
                             {"minutes": 90, "note": "Dashboard screens"}, format="json")
        self.assertEqual(resp.status_code, 201)
        resp = self.api.get(f"/api/jobs/{self.job.id}/")
        self.assertEqual(resp.data["tracked_hours"], 1.5)
        self.assertEqual(resp.data["hourly_total"], 30.0)
        self.auth(self.client_user)
        resp = self.api.post("/api/consultations/",
                             {"freelancer": self.veteran.id, "minutes": 30,
                              "slot": "2027-01-05T10:00:00Z"}, format="json")
        self.assertEqual(resp.status_code, 201)
        resp = self.api.post(f"/api/jobs/{self.job.id}/dispute/",
                             {"reason": "Delivery does not match the brief."},
                             format="json")
        self.assertEqual(resp.status_code, 201)

    def test_presence_and_pool_and_withdraw(self):
        self.auth(self.client_user)
        resp = self.api.get("/api/me/")
        self.assertTrue(resp.data["is_online"])
        self.assertIsNotNone(resp.data["last_seen"])
        resp = self.api.post("/api/talent-pool/",
                             {"freelancer": self.veteran.id}, format="json")
        self.assertTrue(resp.data["saved"])
        self.client_user.wallet_balance = 100
        self.client_user.save()
        resp = self.api.post("/api/withdraw/",
                             {"amount": "50", "method": "bkash", "phone": "123"},
                             format="json")
        self.assertEqual(resp.status_code, 400)
        self.client_user.refresh_from_db()
        self.assertEqual(float(self.client_user.wallet_balance), 100)
        resp = self.api.post("/api/withdraw/", {"amount": "50", "method": "bkash", "phone": "01712345678"}, format="json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data["fee"], "1.00")

    def test_refine_is_domain_specific(self):
        from .services import _fallback_refine
        shop = _fallback_refine("E-commerce website for clothing shop",
                                "online shop, product sell, cart", "Web Development", "300")
        app = _fallback_refine("Mobile app for coaching centre",
                               "students attendance and notice app", "Mobile App", "500")
        self.assertIn("checkout", shop["refined"].lower())
        self.assertIn("push notifications", app["refined"].lower())
        self.assertNotEqual(shop["refined"], app["refined"])

    def test_job_edit_and_delete_with_reason(self):
        self.auth(self.client_user)
        resp = self.api.patch(f"/api/jobs/{self.job.id}/",
                              {"title": "Updated title", "budget": "700"},
                              format="json")
        self.assertEqual(resp.data["title"], "Updated title")
        resp = self.api.delete(f"/api/jobs/{self.job.id}/", {}, format="json")
        self.assertEqual(resp.status_code, 400)
        resp = self.api.delete(f"/api/jobs/{self.job.id}/",
                               {"reason": "Project postponed"}, format="json")
        self.assertEqual(resp.status_code, 200)
        self.job.refresh_from_db()
        self.assertEqual(self.job.status, "CANCELLED")
        self.assertEqual(self.job.delete_reason, "Project postponed")


class MessagingTests(TestCase):
    def test_message_reply_edit_delete(self):
        client = make_user("msgclient", User.Role.CLIENT)
        free = make_user("msgfree", User.Role.FREELANCER)
        c = APIClient()
        c.force_authenticate(client)
        r = c.post("/api/messages/", {"recipient": free.id, "content": "Hello"},
                   format="json")
        self.assertEqual(r.status_code, 201)
        mid = r.data["id"]
        c.force_authenticate(free)
        r = c.post("/api/messages/", {"recipient": client.id,
                                      "content": "Hi, thanks", "reply_to": mid},
                   format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["reply_to"], mid)
        r = c.patch(f"/api/messages/{r.data['id']}/",
                    {"content": "Hi, thank you"}, format="json")
        self.assertTrue(r.data["is_edited"])
        r = c.get("/api/messages/unread-count/")
        self.assertEqual(r.data["unread"], 1)
        r = c.delete(f"/api/messages/{mid}/")
        self.assertEqual(r.status_code, 404)  # not own message
