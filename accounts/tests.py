from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AccountTests(TestCase):
    def test_signup_creates_student_user(self):
        response = self.client.post(
            reverse("signup"),
            {
                "username": "student1",
                "email": "student1@example.com",
                "first_name": "Ana",
                "last_name": "Cruz",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("login"))
        user = User.objects.get(username="student1")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertFalse(user.is_admin_role)

    def test_superuser_defaults_to_admin_role(self):
        admin = User.objects.create_superuser(
            username="root", email="root@example.com", password="StrongPass123!"
        )
        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_admin_role)

    def test_profile_requires_login_and_updates_user(self):
        self.assertRedirects(
            self.client.get(reverse("profile")),
            f"{reverse('login')}?next={reverse('profile')}",
        )
        user = User.objects.create_user(
            username="student2", password="StrongPass123!"
        )
        self.client.force_login(user)
        response = self.client.post(
            reverse("profile"),
            {
                "first_name": "Updated",
                "last_name": "Name",
                "email": "updated@example.com",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Updated")
        self.assertEqual(user.email, "updated@example.com")


    def test_signup_requires_and_enforces_unique_email(self):
        # Missing email is rejected
        response = self.client.post(
            reverse("signup"),
            {
                "username": "noemail",
                "email": "",
                "first_name": "No",
                "last_name": "Email",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="noemail").exists())

        User.objects.create_user(
            username="existing",
            email="dup@example.com",
            password="StrongPass123!",
        )
        # Case-insensitive duplicate email is rejected
        response = self.client.post(
            reverse("signup"),
            {
                "username": "second_user",
                "email": "DUP@example.com",
                "first_name": "Dup",
                "last_name": "User",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")
        self.assertFalse(User.objects.filter(username="second_user").exists())

    def test_profile_blocks_another_users_email_but_allows_own(self):
        User.objects.create_user(
            username="other",
            email="taken@example.com",
            password="StrongPass123!",
        )
        user = User.objects.create_user(
            username="student3",
            email="mine@example.com",
            password="StrongPass123!",
        )
        self.client.force_login(user)

        # Cannot switch to another user's email
        response = self.client.post(
            reverse("profile"),
            {
                "first_name": "Test",
                "last_name": "User",
                "email": "TAKEN@example.com",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")

        # Keeping own email (normalized) succeeds
        response = self.client.post(
            reverse("profile"),
            {
                "first_name": " Test ",
                "last_name": " User ",
                "email": " MINE@example.com ",
            },
        )
        self.assertRedirects(response, reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.first_name, "Test")
        self.assertEqual(user.email, "mine@example.com")