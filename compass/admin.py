from django.contrib import admin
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


class CareerSkillInline(admin.TabularInline):
    model = CareerSkill
    extra = 1


class LearningResourceInline(admin.TabularInline):
    model = LearningResource
    extra = 1


class QuizChoiceInline(admin.TabularInline):
    model = QuizChoice
    extra = 4


class QuizAnswerInline(admin.TabularInline):
    model = QuizAnswer
    extra = 0
    readonly_fields = ("question", "choice")


class SkillRatingInline(admin.TabularInline):
    model = SkillRating
    extra = 0
    readonly_fields = ("skill", "rating")


@admin.register(CareerPath)
class CareerPathAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)
    inlines = [CareerSkillInline, LearningResourceInline]


@admin.register(QuizQuestion)
class QuizQuestionAdmin(admin.ModelAdmin):
    list_display = ("order", "text", "is_active", "created_by")
    list_filter = ("is_active",)
    search_fields = ("text",)
    inlines = [QuizChoiceInline]


@admin.register(QuizChoice)
class QuizChoiceAdmin(admin.ModelAdmin):
    list_display = ("text", "question", "career_path")
    list_filter = ("career_path",)
    search_fields = ("text", "question__text")


@admin.register(QuizAttempt)
class QuizAttemptAdmin(admin.ModelAdmin):
    list_display = ("user", "top_career", "created_at", "updated_at")
    list_filter = ("top_career", "created_at")
    search_fields = ("user__username",)
    inlines = [QuizAnswerInline]


@admin.register(QuizAnswer)
class QuizAnswerAdmin(admin.ModelAdmin):
    list_display = ("attempt", "question", "choice")
    list_filter = ("question",)


@admin.register(SkillAssessment)
class SkillAssessmentAdmin(admin.ModelAdmin):
    list_display = ("user", "career_path", "created_at")
    list_filter = ("career_path", "created_at")
    search_fields = ("user__username",)
    inlines = [SkillRatingInline]


@admin.register(FeedbackSurvey)
class FeedbackSurveyAdmin(admin.ModelAdmin):
    list_display = ("user", "overall_rating", "quiz_helpfulness", "ease_of_use", "created_at")
    list_filter = ("overall_rating", "created_at")
    search_fields = ("user__username", "comments")
