from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class CareerPath(models.Model):
    name = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    job_roles = models.TextField(
        blank=True,
        help_text="Comma-separated or newline-separated sample job roles.",
    )

    def get_job_roles_list(self):
        if not self.job_roles:
            return []
        roles = []
        for line in self.job_roles.splitlines():
            for part in line.split(","):
                cleaned = part.strip()
                if cleaned:
                    roles.append(cleaned)
        return roles

    def __str__(self):
        return self.name


class QuizQuestion(models.Model):
    text = models.CharField(max_length=255)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="created_questions")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.text


class QuizChoice(models.Model):
    question = models.ForeignKey(
        QuizQuestion, on_delete=models.CASCADE, related_name="choices")
    text = models.CharField(max_length=255)
    career_path = models.ForeignKey(
        CareerPath, on_delete=models.PROTECT, related_name="choices")

    def __str__(self):
        return f"{self.text} -> {self.career_path}"


class QuizAttempt(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name="quiz_attempts")
    top_career = models.ForeignKey(
        CareerPath, null=True, blank=True,
        on_delete=models.SET_NULL, related_name="top_attempts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.created_at:%Y-%m-%d}"


class QuizAnswer(models.Model):
    attempt = models.ForeignKey(
        QuizAttempt, on_delete=models.CASCADE, related_name="answers")
    
    # PROTECT: a question or choice that students have answered cannot be
    question = models.ForeignKey(QuizQuestion, on_delete=models.PROTECT)
    choice = models.ForeignKey(QuizChoice, on_delete=models.PROTECT)

    class Meta:
        unique_together = ("attempt", "question")

    def clean(self):
        super().clean()
        if (
            self.choice_id
            and self.question_id
            and self.choice.question_id != self.question_id
        ):
            raise ValidationError(
                {"choice": "Selected choice does not belong to the specified question."}
            )


class CareerSkill(models.Model):
    career_path = models.ForeignKey(
        CareerPath, on_delete=models.CASCADE, related_name="skills"
    )
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    target_level = models.PositiveSmallIntegerField(
        default=4,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )

    class Meta:
        unique_together = ("career_path", "name")
        ordering = ["id"]

    def __str__(self):
        return f"{self.career_path.name}: {self.name} (Target {self.target_level}/5)"


class LearningResource(models.Model):
    class ResourceType(models.TextChoices):
        COURSE = "Course", "Course"
        DOCS = "Docs", "Documentation"
        PRACTICE = "Practice", "Practice"
        VIDEO = "Video", "Video"

    career_path = models.ForeignKey(
        CareerPath, on_delete=models.CASCADE, related_name="resources"
    )
    title = models.CharField(max_length=150)
    url = models.URLField()
    resource_type = models.CharField(
        max_length=30,
        choices=ResourceType.choices,
        default=ResourceType.COURSE,
    )
    is_free = models.BooleanField(default=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.title} ({self.career_path.name})"


class SkillAssessment(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="skill_assessments",
    )
    career_path = models.ForeignKey(
        CareerPath,
        on_delete=models.PROTECT,
        related_name="skill_assessments",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.career_path.name} ({self.created_at:%Y-%m-%d})"


class SkillRating(models.Model):
    assessment = models.ForeignKey(
        SkillAssessment, on_delete=models.CASCADE, related_name="ratings"
    )
    skill = models.ForeignKey(CareerSkill, on_delete=models.PROTECT)
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )

    class Meta:
        unique_together = ("assessment", "skill")

    def clean(self):
        super().clean()
        if (
            self.skill_id
            and self.assessment_id
            and self.skill.career_path_id != self.assessment.career_path_id
        ):
            raise ValidationError(
                {"skill": "Selected skill does not belong to the assessed career path."}
            )


class FeedbackSurvey(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="feedback_surveys",
    )
    overall_rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    quiz_helpfulness = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    ease_of_use = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comments = models.TextField(blank=True, max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                name="unique_feedback_per_user",
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.overall_rating}/5 ({self.created_at:%Y-%m-%d})"