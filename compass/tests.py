from io import StringIO

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.template.loader import render_to_string
from django.test import TestCase, override_settings
from django.urls import reverse

from .analytics import build_analytics_summary
from .models import (
    CareerPath,
    CareerSkill,
    FeedbackSurvey,
    LearningResource,
    QuizAnswer,
    QuizAttempt,
    QuizChoice,
    QuizQuestion,
    SkillAssessment,
    SkillRating,
)

User = get_user_model()


class CompassAdminCrudTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="student",
            password="StrongPass123!",
            role=User.Role.STUDENT,
        )
        self.admin = User.objects.create_user(
            username="admin_user",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.coding = CareerPath.objects.create(
            name="Coding", description="Software engineering"
        )
        self.design = CareerPath.objects.create(
            name="UI/UX Design", description="Product and interface design"
        )

    def test_admin_panel_requires_admin_role(self):
        self.client.force_login(self.student)
        for url_name in ["admin_panel", "career_create", "question_create"]:
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 403)

        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin_panel"))
        self.assertEqual(response.status_code, 200)

    def test_career_path_crud_and_duplicate_validation(self):
        self.client.force_login(self.admin)
        # Case-insensitive duplicate blocked
        response = self.client.post(
            reverse("career_create"),
            {"name": "coding", "description": "Duplicate"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(CareerPath.objects.count(), 2)

        # Create valid career
        response = self.client.post(
            reverse("career_create"),
            {"name": "Networking", "description": "Routers and infrastructure"},
        )
        self.assertRedirects(response, reverse("admin_panel"))
        networking = CareerPath.objects.get(name="Networking")

        # Update career
        response = self.client.post(
            reverse("career_update", args=[networking.pk]),
            {"name": "Networking", "description": "Cloud & campus networks"},
        )
        self.assertRedirects(response, reverse("admin_panel"))
        networking.refresh_from_db()
        self.assertEqual(networking.description, "Cloud & campus networks")

        # Delete career
        response = self.client.post(reverse("career_delete", args=[networking.pk]))
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertFalse(CareerPath.objects.filter(pk=networking.pk).exists())

    def test_question_and_choices_crud_and_protected_career(self):
        self.client.force_login(self.admin)

        # Reject question with fewer than 2 choices
        bad_payload = {
            "text": "What do you prefer?",
            "order": 1,
            "is_active": "on",
            "choices-TOTAL_FORMS": "4",
            "choices-INITIAL_FORMS": "0",
            "choices-MIN_NUM_FORMS": "0",
            "choices-MAX_NUM_FORMS": "1000",
            "choices-0-text": "Write APIs",
            "choices-0-career_path": str(self.coding.pk),
            "choices-1-text": "",
            "choices-1-career_path": "",
            "choices-2-text": "",
            "choices-2-career_path": "",
            "choices-3-text": "",
            "choices-3-career_path": "",
        }
        response = self.client.post(reverse("question_create"), bad_payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QuizQuestion.objects.count(), 0)

        # Create question with 2 valid choices
        good_payload = {
            **bad_payload,
            "choices-1-text": "Design wireframes",
            "choices-1-career_path": str(self.design.pk),
        }
        response = self.client.post(reverse("question_create"), good_payload)
        self.assertRedirects(response, reverse("admin_panel"))
        question = QuizQuestion.objects.get()
        self.assertEqual(question.created_by, self.admin)
        self.assertEqual(question.choices.count(), 2)

        # ProtectedError handled cleanly when deleting referenced CareerPath
        response = self.client.post(reverse("career_delete", args=[self.coding.pk]))
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertTrue(CareerPath.objects.filter(pk=self.coding.pk).exists())

        # Update question
        c1, c2 = list(question.choices.order_by("id"))
        update_payload = {
            "text": "Which task excites you most?",
            "order": 2,
            "is_active": "on",
            "choices-TOTAL_FORMS": "3",
            "choices-INITIAL_FORMS": "2",
            "choices-MIN_NUM_FORMS": "0",
            "choices-MAX_NUM_FORMS": "1000",
            "choices-0-id": str(c1.pk),
            "choices-0-question": str(question.pk),
            "choices-0-text": "Build web apps",
            "choices-0-career_path": str(self.coding.pk),
            "choices-1-id": str(c2.pk),
            "choices-1-question": str(question.pk),
            "choices-1-text": "Design UI prototypes",
            "choices-1-career_path": str(self.design.pk),
            "choices-2-id": "",
            "choices-2-question": str(question.pk),
            "choices-2-text": "",
            "choices-2-career_path": "",
        }
        response = self.client.post(
            reverse("question_update", args=[question.pk]), update_payload
        )
        self.assertRedirects(response, reverse("admin_panel"))
        question.refresh_from_db()
        self.assertEqual(question.text, "Which task excites you most?")
        self.assertEqual(question.order, 2)

        # Delete question
        response = self.client.post(reverse("question_delete", args=[question.pk]))
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertEqual(QuizQuestion.objects.count(), 0)

    def test_quiz_answer_clean_validates_choice_belongs_to_question(self):
        q1 = QuizQuestion.objects.create(text="Q1", order=1)
        q2 = QuizQuestion.objects.create(text="Q2", order=2)
        c1 = QuizChoice.objects.create(
            question=q1, text="C1", career_path=self.coding
        )
        c2 = QuizChoice.objects.create(
            question=q2, text="C2", career_path=self.design
        )
        attempt = QuizAttempt.objects.create(user=self.student)

        bad_answer = QuizAnswer(attempt=attempt, question=q1, choice=c2)
        with self.assertRaises(ValidationError):
            bad_answer.full_clean()

        good_answer = QuizAnswer(attempt=attempt, question=q1, choice=c1)
        good_answer.full_clean()

    def test_seed_quiz_command_is_idempotent(self):
        out = StringIO()
        call_command("seed_quiz", stdout=out)
        self.assertEqual(CareerPath.objects.count(), 4)
        self.assertEqual(QuizQuestion.objects.count(), 6)
        self.assertEqual(QuizChoice.objects.count(), 24)

        call_command("seed_quiz", stdout=out)
        self.assertEqual(CareerPath.objects.count(), 4)
        self.assertEqual(QuizQuestion.objects.count(), 6)
        self.assertEqual(QuizChoice.objects.count(), 24)

    def test_duplicate_choice_text_on_question_is_rejected(self):
        self.client.force_login(self.admin)
        payload = {
            "text": "Duplicate choices test?",
            "order": 1,
            "is_active": "on",
            "choices-TOTAL_FORMS": "4",
            "choices-INITIAL_FORMS": "0",
            "choices-MIN_NUM_FORMS": "0",
            "choices-MAX_NUM_FORMS": "1000",
            "choices-0-text": "Write APIs",
            "choices-0-career_path": str(self.coding.pk),
            "choices-1-text": "write apis",
            "choices-1-career_path": str(self.design.pk),
            "choices-2-text": "",
            "choices-2-career_path": "",
            "choices-3-text": "",
            "choices-3-career_path": "",
        }
        response = self.client.post(reverse("question_create"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Answer choices for a question must be unique.")
        self.assertEqual(QuizQuestion.objects.count(), 0)

    def test_answered_question_and_choice_cannot_be_deleted(self):
        q = QuizQuestion.objects.create(text="Answered Q", order=1)
        c1 = QuizChoice.objects.create(question=q, text="Opt 1", career_path=self.coding)
        c2 = QuizChoice.objects.create(question=q, text="Opt 2", career_path=self.design)
        c3 = QuizChoice.objects.create(question=q, text="Opt 3", career_path=self.coding)
        attempt = QuizAttempt.objects.create(user=self.student, top_career=self.coding)
        QuizAnswer.objects.create(attempt=attempt, question=q, choice=c1)

        self.client.force_login(self.admin)

        # Deleting the question is blocked by ProtectedError
        response = self.client.post(reverse("question_delete", args=[q.pk]), follow=True)
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertContains(response, "already has student answers")
        self.assertTrue(QuizQuestion.objects.filter(pk=q.pk).exists())

        # Removing the answered choice via edit is also blocked by ProtectedError
        update_payload = {
            "text": "Answered Q",
            "order": 1,
            "is_active": "on",
            "choices-TOTAL_FORMS": "3",
            "choices-INITIAL_FORMS": "3",
            "choices-MIN_NUM_FORMS": "0",
            "choices-MAX_NUM_FORMS": "1000",
            "choices-0-id": str(c1.pk),
            "choices-0-question": str(q.pk),
            "choices-0-text": "Opt 1",
            "choices-0-career_path": str(self.coding.pk),
            "choices-0-DELETE": "on",
            "choices-1-id": str(c2.pk),
            "choices-1-question": str(q.pk),
            "choices-1-text": "Opt 2",
            "choices-1-career_path": str(self.design.pk),
            "choices-2-id": str(c3.pk),
            "choices-2-question": str(q.pk),
            "choices-2-text": "Opt 3",
            "choices-2-career_path": str(self.coding.pk),
        }
        response = self.client.post(reverse("question_update", args=[q.pk]), update_payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already answered cannot be removed")
        self.assertTrue(QuizChoice.objects.filter(pk=c1.pk).exists())

    def test_get_delete_views_render_confirmation_without_deleting(self):
        q = QuizQuestion.objects.create(text="Keep me", order=1)
        self.client.force_login(self.admin)

        career_get = self.client.get(reverse("career_delete", args=[self.coding.pk]))
        self.assertEqual(career_get.status_code, 200)
        self.assertContains(career_get, "Confirm Delete")
        self.assertTrue(CareerPath.objects.filter(pk=self.coding.pk).exists())

        question_get = self.client.get(reverse("question_delete", args=[q.pk]))
        self.assertEqual(question_get.status_code, 200)
        self.assertContains(question_get, "Confirm Delete")
        self.assertTrue(QuizQuestion.objects.filter(pk=q.pk).exists())    


class StudentQuizFlowTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="student1", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.other_student = User.objects.create_user(
            username="student2", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.admin = User.objects.create_user(
            username="admin1", password="StrongPass123!", role=User.Role.ADMIN
        )
        self.coding = CareerPath.objects.create(name="Coding")
        self.design = CareerPath.objects.create(name="UI/UX Design")
        self.q1 = QuizQuestion.objects.create(text="Question one?", order=1)
        self.q2 = QuizQuestion.objects.create(text="Question two?", order=2)

        self.q1_code = QuizChoice.objects.create(
            question=self.q1, text="Build apps", career_path=self.coding
        )
        self.q1_design = QuizChoice.objects.create(
            question=self.q1, text="Design Screens", career_path=self.design
        )

        self.q2_code = QuizChoice.objects.create(
            question=self.q2, text="Debug code", career_path=self.coding
        )
        self.q2_design = QuizChoice.objects.create(
            question=self.q2, text="Test usability", career_path=self.design
        )


    # -----This section is a helper functions----
    #The _payload function builds the form data a browser would send when a user submits a quiz
    def _payload(self, c1, c2):
        return {f"question_{self.q1.pk}": c1.pk, f"question_{self.q2.pk}": c2.pk}

    #The _make_Attempt creates a finished quiz attempt in the databse
    def _make_attempt(self, user):
        attempt = QuizAttempt.objects.create(user=user, top_career=self.coding)
        QuizAnswer.objects.create(attempt=attempt, question=self.q1, choice=self.q1_code)
        QuizAnswer.objects.create(attempt=attempt, question=self.q2, choice=self.q2_code)
        return attempt
    #----- End of helper section----


    #---Access control tests---
    def test_quiz_requires_login(self):
        response = self.client.get(reverse("quiz_take")) #fake browser (nobody is logged in)
        self.assertEqual(response.status_code, 302) # redirect (Logout user should be sent in the login page)
        self.assertIn("login", response.url)

    def test_admin_cannot_take_quiz(self):
        self.client.force_login(self.admin) #login as admin without typing password
        response = self.client.get(reverse("quiz_take"))
        self.assertRedirects(response, reverse("dashboard")) #The StudentRequiredMixin blocks the admin and send it to the dashboard

        #if admin tries to POST answers the system blocks it
        response = self.client.post(
            reverse("quiz_take"), self._payload(self.q1_code, self.q2_code)
        )
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(QuizAttempt.objects.count(), 0) #nothing is saved in the database


         # ---- Taking the quiz (Create) ----
    def test_student_can_open_quiz(self):
        self.client.force_login(self.student) #logged in as student without typing the pass
        response = self.client.get(reverse("quiz_take"))
        self.assertEqual(response.status_code, 200) # page loaded (fine)
        self.assertContains(response, "Question one?") # question is shown

    def test_incomplete_submission_is_rejected(self):
        self.client.force_login(self.student)

        #if user only answer q1 but leave the others blank, the system will tell the user this:
        response = self.client.post(
            reverse("quiz_take"), {f"question_{self.q1.pk}": self.q1_code.pk}
        )
        #then it will show the page again with a Error message
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Please select an answer")
        self.assertEqual(QuizAttempt.objects.count(), 0) #no half-finished attempt was saved in the database

    def test_valid_submission_saves_attempt_linked_to_user(self):
        self.client.force_login(self.student)

        #Answers here are both coding
        response = self.client.post(
            reverse("quiz_take"), self._payload(self.q1_code, self.q2_code)
        )

        attempt = QuizAttempt.objects.get() #only one attempt should exist
        #then it redirects it to the results page
        self.assertRedirects(response, reverse("quiz_result", args=[attempt.pk]))
        self.assertEqual(attempt.user, self.student) #this line links to the logged in user
        self.assertEqual(attempt.top_career, self.coding) #and this one computes the winning career
        self.assertEqual(attempt.answers.count(), 2) #this one saved the answer (one per question)


        # ---- Viewing results (Read) ----
    def test_result_page_shows_breakdown(self):
        attempt = self._make_attempt(self.student)
        self.client.force_login(self.student)
        response = self.client.get(reverse("quiz_result", args=[attempt.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Coding") #career appaers on the page

    def test_student_cannot_view_other_students_result(self):
        attempt = self._make_attempt(self.other_student) #belongs to other user (ex: student 2)
        self.client.force_login(self.student) #but it is logged in to other user (ex: student 1)
        response = self.client.get(reverse("quiz_result", args=[attempt.pk]))

        #it throws the "could not be found" coz it views only the user's "OWN" attempt
        self.assertEqual(response.status_code, 404) 

    def test_admin_can_view_any_result(self):
        attempt = self._make_attempt(self.student)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("quiz_result", args=[attempt.pk]))
        #only admin can see any user's results
        self.assertEqual(response.status_code, 200)



        #---Deleting attempts (Delete) ---
    def test_student_can_delete_own_attempt(self):
        attempt = self._make_attempt(self.student)
        self.client.force_login(self.student)
        response = self.client.post(reverse("attempt_delete", args=[attempt.pk]))
        self.assertRedirects(response, reverse("dashboard"))
        self.assertFalse(QuizAttempt.objects.filter(pk=attempt.pk).exists())
        self.assertEqual(QuizAnswer.objects.count(), 0) #answers are deleted too 

    def test_student_cannot_delete_other_students_attempt(self):
        attempt = self._make_attempt(self.other_student)
        self.client.force_login(self.student)
        response = self.client.post(reverse("attempt_delete", args=[attempt.pk]))
        self.assertEqual(response.status_code, 404)
        #attempt must still be in the database and not deleted
        self.assertTrue(QuizAttempt.objects.filter(pk=attempt.pk).exists())



        #---Role-based Dashboard---
    def test_dashboard_shows_history_only_for_students(self):
        self._make_attempt(self.student)
        self._make_attempt(self.other_student)
        self.client.force_login(self.student)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200) #shows the page dashboard if user is student

        #Two attempts exists but the student only sees their own one
        self.assertEqual(response.context["attempt_count"], 1)

        #admin dashboard cant contain the student quiz history section
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard"))
        self.assertNotContains(response, "My quiz history")




    def test_top_career_changes_with_answers(self):
        self.client.force_login(self.student)
        #both answer are design so the dominant career should be UI/UX
        self.client.post(
            reverse("quiz_take"), self._payload(self.q1_design, self.q2_design) 
        )
        attempt = QuizAttempt.objects.get()
        self.assertEqual(attempt.top_career, self.design)


        #---Admin dashboard, empty quiz guard & result ordering tests

    def test_admin_panel_lists_recent_attempts(self):
        self._make_attempt(self.student)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin_panel"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["recent_attempts"]), 1)

    def test_submitting_with_no_active_questions_saves_nothing(self):
        QuizQuestion.objects.update(is_active=False)
        self.client.force_login(self.student)
        response = self.client.post(reverse("quiz_take"), {})
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(QuizAttempt.objects.count(), 0) #does not save it

    def test_result_answers_follow_question_order(self):
        attempt = self._make_attempt(self.student)
        self.client.force_login(self.student)
        response = self.client.get(reverse("quiz_result", args=[attempt.pk]))
        questions = [a.question for a in response.context["answers"]]
        self.assertEqual(questions, [self.q1, self.q2])

    def test_tied_top_careers_are_all_shown_on_result(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("quiz_take"),
            self._payload(self.q1_code, self.q2_design),
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [c.name for c in response.context["top_careers"]],
            ["Coding", "UI/UX Design"],
        )
        self.assertContains(response, "It's a tie!")

    def test_tampered_or_invalid_choice_id_is_rejected(self):
        self.client.force_login(self.student)
        response = self.client.post(
            reverse("quiz_take"),
            {
                f"question_{self.q1.pk}": self.q2_code.pk,  # wrong question's choice
                f"question_{self.q2.pk}": "99999",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(QuizAttempt.objects.count(), 0)

    def test_get_attempt_delete_shows_confirmation_without_deleting(self):
        attempt = self._make_attempt(self.student)
        self.client.force_login(self.student)
        response = self.client.get(reverse("attempt_delete", args=[attempt.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Confirm Delete")
        self.assertTrue(QuizAttempt.objects.filter(pk=attempt.pk).exists())

    @override_settings(
        DEBUG=False,
        ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    )
    def test_custom_error_pages_render_for_404_403_and_500(self):
        self.client.force_login(self.student)

        not_found = self.client.get(reverse("quiz_result", args=[99999]))
        self.assertEqual(not_found.status_code, 404)
        self.assertTemplateUsed(not_found, "404.html")
        self.assertContains(not_found, "Page not found", status_code=404)

        forbidden = self.client.get(reverse("admin_panel"))
        self.assertEqual(forbidden.status_code, 403)
        self.assertTemplateUsed(forbidden, "403.html")
        self.assertContains(forbidden, "Access denied", status_code=403)

        rendered_500 = render_to_string("500.html")
        self.assertIn("Something went wrong", rendered_500)


class ExplorationSkillsFeedbackAnalyticsTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="student_one",
            password="StrongPass123!",
            role=User.Role.STUDENT,
        )
        self.other_student = User.objects.create_user(
            username="student_two",
            password="StrongPass123!",
            role=User.Role.STUDENT,
        )
        self.admin = User.objects.create_user(
            username="admin_one",
            password="StrongPass123!",
            role=User.Role.ADMIN,
        )
        self.coding = CareerPath.objects.create(
            name="Coding",
            description="Software engineering",
            job_roles="Backend Developer, Full-Stack Engineer",
        )
        self.design = CareerPath.objects.create(
            name="UI/UX Design",
            description="Interface design",
            job_roles="Product Designer",
        )
        self.skill_py = CareerSkill.objects.create(
            career_path=self.coding,
            name="Python",
            description="Core Python programming",
            target_level=4,
        )
        self.skill_sql = CareerSkill.objects.create(
            career_path=self.coding,
            name="SQL",
            description="Relational queries",
            target_level=4,
        )
        self.skill_figma = CareerSkill.objects.create(
            career_path=self.design,
            name="Figma",
            target_level=4,
        )
        LearningResource.objects.create(
            career_path=self.coding,
            title="Django Docs",
            url="https://docs.djangoproject.com/",
            resource_type=LearningResource.ResourceType.DOCS,
            is_free=True,
        )

    def test_explore_views_require_login_and_render_details(self):
        self.assertEqual(self.client.get(reverse("explore_list")).status_code, 302)
        self.client.force_login(self.student)

        list_resp = self.client.get(reverse("explore_list"))
        self.assertEqual(list_resp.status_code, 200)
        self.assertContains(list_resp, "Coding")

        detail_resp = self.client.get(reverse("explore_detail", args=[self.coding.pk]))
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, "Backend Developer")
        self.assertContains(detail_resp, "Python")
        self.assertContains(detail_resp, "Django Docs")

        self.assertEqual(
            self.client.get(reverse("explore_detail", args=[99999])).status_code, 404
        )

    def test_seed_quiz_populates_skills_and_resources_idempotently(self):
        call_command("seed_quiz", stdout=StringIO())
        call_command("seed_quiz", stdout=StringIO())
        self.assertGreaterEqual(self.coding.skills.count(), 5)
        self.assertGreaterEqual(self.coding.resources.count(), 3)
        self.coding.refresh_from_db()
        self.assertTrue(len(self.coding.get_job_roles_list()) >= 2)

    def test_skill_assessment_requires_login_and_blocks_admin(self):
        url = reverse("skill_assess", args=[self.coding.pk])
        self.assertEqual(self.client.get(url).status_code, 302)

        self.client.force_login(self.admin)
        resp = self.client.get(url)
        self.assertRedirects(resp, reverse("dashboard"))

    def test_valid_skill_assessment_saves_and_computes_gaps(self):
        self.client.force_login(self.student)
        resp = self.client.post(
            reverse("skill_assess", args=[self.coding.pk]),
            {
                f"skill_{self.skill_py.pk}": "4",
                f"skill_{self.skill_sql.pk}": "2",
            },
        )
        assessment = SkillAssessment.objects.get()
        self.assertRedirects(resp, reverse("skill_result", args=[assessment.pk]))

        result_resp = self.client.get(reverse("skill_result", args=[assessment.pk]))
        self.assertEqual(result_resp.status_code, 200)
        self.assertEqual(result_resp.context["gap_count"], 1)
        self.assertEqual(result_resp.context["readiness_percent"], 75.0)
        self.assertContains(result_resp, "Met / Exceeded")
        self.assertContains(result_resp, "Needs Focus")

    def test_incomplete_skill_assessment_is_rejected(self):
        self.client.force_login(self.student)
        resp = self.client.post(
            reverse("skill_assess", args=[self.coding.pk]),
            {f"skill_{self.skill_py.pk}": "4"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(SkillAssessment.objects.count(), 0)

    def test_skill_rating_clean_rejects_mismatched_career_skill(self):
        assessment = SkillAssessment.objects.create(
            user=self.student, career_path=self.coding
        )
        bad_rating = SkillRating(
            assessment=assessment, skill=self.skill_figma, rating=3
        )
        with self.assertRaises(ValidationError):
            bad_rating.full_clean()

    def test_student_cannot_view_or_delete_other_students_skill_assessment(self):
        assessment = SkillAssessment.objects.create(
            user=self.student, career_path=self.coding
        )
        self.client.force_login(self.other_student)
        self.assertEqual(
            self.client.get(reverse("skill_result", args=[assessment.pk])).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(reverse("skill_delete", args=[assessment.pk])).status_code,
            404,
        )
        self.assertTrue(SkillAssessment.objects.filter(pk=assessment.pk).exists())

    def test_feedback_survey_submission_and_validation(self):
        self.client.force_login(self.student)
        bad_resp = self.client.post(
            reverse("feedback_create"),
            {
                "overall_rating": "6",
                "quiz_helpfulness": "4",
                "ease_of_use": "5",
                "comments": "Invalid rating",
            },
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertEqual(FeedbackSurvey.objects.count(), 0)

        good_resp = self.client.post(
            reverse("feedback_create"),
            {
                "overall_rating": "5",
                "quiz_helpfulness": "4",
                "ease_of_use": "5",
                "comments": "  Very helpful guidance!  ",
            },
        )
        self.assertRedirects(good_resp, reverse("dashboard"))
        survey = FeedbackSurvey.objects.get()
        self.assertEqual(survey.user, self.student)
        self.assertEqual(survey.comments, "Very helpful guidance!")

    def test_pandas_analytics_and_dashboard_access_control(self):
        # Empty DB summary should work cleanly
        empty_summary = build_analytics_summary()
        self.assertEqual(empty_summary["total_attempts"], 0)
        self.assertEqual(empty_summary["career_stats"], [])
        self.assertEqual(empty_summary["skill_gaps"], [])

        # Populate sample data
        QuizAttempt.objects.create(user=self.student, top_career=self.coding)
        QuizAttempt.objects.create(user=self.other_student, top_career=self.coding)
        QuizAttempt.objects.create(user=self.other_student, top_career=self.design)

        assessment = SkillAssessment.objects.create(
            user=self.student, career_path=self.coding
        )
        SkillRating.objects.create(assessment=assessment, skill=self.skill_py, rating=4)
        SkillRating.objects.create(assessment=assessment, skill=self.skill_sql, rating=2)

        FeedbackSurvey.objects.create(
            user=self.student,
            overall_rating=5,
            quiz_helpfulness=4,
            ease_of_use=5,
            comments="Great app",
        )

        summary = build_analytics_summary()
        self.assertEqual(summary["total_attempts"], 3)
        self.assertEqual(summary["career_stats"][0]["career_name"], "Coding")
        self.assertEqual(summary["career_stats"][0]["count"], 2)
        self.assertEqual(summary["skill_gaps"][0]["skill_name"], "SQL")
        self.assertEqual(summary["skill_gaps"][0]["avg_gap"], 2.0)
        self.assertEqual(summary["survey_summary"]["avg_overall"], 5.0)

        # Student receives 403; Admin receives 200
        self.client.force_login(self.student)
        self.assertEqual(
            self.client.get(reverse("analytics_dashboard")).status_code, 403
        )

        self.client.force_login(self.admin)
        admin_resp = self.client.get(reverse("analytics_dashboard"))
        self.assertEqual(admin_resp.status_code, 200)
        self.assertContains(admin_resp, "Analytics Dashboard")
        self.assertContains(admin_resp, "Great app")




