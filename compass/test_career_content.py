"""Tests for the admin screen that manages a career's skills and learning resources,
and for the one-feedback-per-student rule."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    CareerPath,
    CareerSkill,
    FeedbackSurvey,
    LearningResource,
    SkillAssessment,
    SkillRating,
)

User = get_user_model()


def formset_data(prefix, rows, initial=0):
    """Build POST data for an inline formset; each row is a dict of field values."""
    data = {
        f"{prefix}-TOTAL_FORMS": str(len(rows)),
        f"{prefix}-INITIAL_FORMS": str(initial),
        f"{prefix}-MIN_NUM_FORMS": "0",
        f"{prefix}-MAX_NUM_FORMS": "1000",
    }
    for index, row in enumerate(rows):
        for key, value in row.items():
            data[f"{prefix}-{index}-{key}"] = value
    return data


class CareerContentAdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="content_admin", password="StrongPass123!", role=User.Role.ADMIN
        )
        self.student = User.objects.create_user(
            username="content_student", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.career = CareerPath.objects.create(name="Coding", description="Build software.")
        self.url = reverse("career_content", args=[self.career.pk])

    def post(self, skill_rows=(), resource_rows=(), skill_initial=0, resource_initial=0):
        data = {}
        data.update(formset_data("skills", list(skill_rows), skill_initial))
        data.update(formset_data("resources", list(resource_rows), resource_initial))
        return self.client.post(self.url, data)

    def test_login_is_required(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_student_is_blocked_from_the_page_and_from_saving(self):
        self.client.force_login(self.student)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        response = self.post(skill_rows=[{"name": "Git", "target_level": "4"}])
        self.assertEqual(response.status_code, 403)
        self.assertEqual(CareerSkill.objects.count(), 0)

    def test_admin_can_open_the_page(self):
        self.client.force_login(self.admin)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Required Skills")

    def test_unknown_career_returns_404(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("career_content", args=[99999]))
        self.assertEqual(response.status_code, 404)

    def test_admin_can_add_skills_and_resources(self):
        self.client.force_login(self.admin)
        response = self.post(
            skill_rows=[{"name": " Git ", "description": "Version control", "target_level": "4"}],
            resource_rows=[
                {
                    "title": "freeCodeCamp",
                    "url": "https://www.freecodecamp.org/",
                    "resource_type": "Course",
                    "is_free": "on",
                }
            ],
        )
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertEqual(self.career.skills.get().name, "Git")
        self.assertTrue(self.career.resources.get().is_free)

    def test_blank_extra_rows_are_ignored(self):
        self.client.force_login(self.admin)
        response = self.post(
            skill_rows=[{"name": "", "description": "", "target_level": "4"}],
            resource_rows=[{"title": "", "url": "", "resource_type": "Course", "is_free": "on"}],
        )
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertEqual(CareerSkill.objects.count(), 0)
        self.assertEqual(LearningResource.objects.count(), 0)

    def test_duplicate_skill_names_are_rejected(self):
        self.client.force_login(self.admin)
        response = self.post(
            skill_rows=[
                {"name": "Git", "target_level": "4"},
                {"name": "git", "target_level": "3"},
            ]
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "must be unique")
        self.assertEqual(CareerSkill.objects.count(), 0)

    def test_target_level_outside_1_to_5_is_rejected(self):
        self.client.force_login(self.admin)
        for bad_value in ("0", "6", "abc"):
            with self.subTest(value=bad_value):
                response = self.post(skill_rows=[{"name": "Git", "target_level": bad_value}])
                self.assertEqual(response.status_code, 200)
        self.assertEqual(CareerSkill.objects.count(), 0)

    def test_invalid_resource_link_is_rejected(self):
        self.client.force_login(self.admin)
        response = self.post(
            resource_rows=[
                {"title": "Bad", "url": "javascript:alert(1)", "resource_type": "Course"}
            ]
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(LearningResource.objects.count(), 0)

    def test_admin_can_remove_an_unrated_skill(self):
        skill = CareerSkill.objects.create(career_path=self.career, name="Git", target_level=4)
        self.client.force_login(self.admin)
        response = self.post(
            skill_rows=[
                {"id": skill.pk, "career_path": self.career.pk, "name": "Git", "target_level": "4", "DELETE": "on"}
            ],
            skill_initial=1,
        )
        self.assertRedirects(response, reverse("admin_panel"))
        self.assertEqual(CareerSkill.objects.count(), 0)

    def test_a_skill_that_students_rated_cannot_be_removed(self):
        skill = CareerSkill.objects.create(career_path=self.career, name="Git", target_level=4)
        assessment = SkillAssessment.objects.create(user=self.student, career_path=self.career)
        SkillRating.objects.create(assessment=assessment, skill=skill, rating=3)
        self.client.force_login(self.admin)
        response = self.post(
            skill_rows=[
                {"id": skill.pk, "career_path": self.career.pk, "name": "Git", "target_level": "4", "DELETE": "on"}
            ],
            skill_initial=1,
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "already rated")
        self.assertTrue(CareerSkill.objects.filter(pk=skill.pk).exists())

    def test_admin_panel_links_to_the_page_and_shows_counts(self):
        CareerSkill.objects.create(career_path=self.career, name="Git", target_level=4)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("admin_panel"))
        self.assertContains(response, self.url)
        self.assertContains(response, "Skills &amp; resources")


class FeedbackOncePerStudentTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(
            username="reviewer", password="StrongPass123!", role=User.Role.STUDENT
        )
        self.admin = User.objects.create_user(
            username="reviewer_admin", password="StrongPass123!", role=User.Role.ADMIN
        )
        self.payload = {
            "overall_rating": "5",
            "quiz_helpfulness": "4",
            "ease_of_use": "5",
            "comments": "Helpful.",
        }

    def test_feedback_requires_login(self):
        response = self.client.get(reverse("feedback_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("login", response.url)

    def test_admin_cannot_submit_feedback(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("feedback_create"), self.payload)
        self.assertRedirects(response, reverse("dashboard"))
        self.assertEqual(FeedbackSurvey.objects.count(), 0)

    def test_a_second_submission_is_not_saved(self):
        self.client.force_login(self.student)
        self.client.post(reverse("feedback_create"), self.payload)
        second = self.client.post(
            reverse("feedback_create"), {**self.payload, "overall_rating": "1"}
        )
        self.assertRedirects(second, reverse("dashboard"))
        survey = FeedbackSurvey.objects.get()
        self.assertEqual(survey.overall_rating, 5)

    def test_opening_the_form_again_redirects_to_the_dashboard(self):
        self.client.force_login(self.student)
        self.client.post(reverse("feedback_create"), self.payload)
        response = self.client.get(reverse("feedback_create"))
        self.assertRedirects(response, reverse("dashboard"))