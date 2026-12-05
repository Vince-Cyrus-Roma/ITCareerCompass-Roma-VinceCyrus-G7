from django.urls import path

from .views import (
    AdminPanelView,
    AnalyticsDashboardView,
    CareerExploreDetailView,
    CareerExploreListView,
    CareerPathCreateView,
    CareerPathDeleteView,
    CareerPathUpdateView,
    DashboardView,
    FeedbackSurveyCreateView,
    QuestionCreateView,
    QuestionDeleteView,
    QuestionUpdateView,
    QuizAttemptDeleteView,
    QuizResultView,
    QuizTakeView,
    SkillAssessmentDeleteView,
    SkillAssessmentResultView,
    SkillAssessmentSelectView,
    SkillAssessmentTakeView,
    CareerContentView
)

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("admin-panel/", AdminPanelView.as_view(), name="admin_panel"),
    path("analytics/", AnalyticsDashboardView.as_view(), name="analytics_dashboard"),
    path("admin-panel/careers/new/", CareerPathCreateView.as_view(), name="career_create"),
    path(
        "admin-panel/careers/<int:pk>/content/",
        CareerContentView.as_view(),
        name="career_content"
    ),
    path(
        "admin-panel/careers/<int:pk>/edit/",
        CareerPathUpdateView.as_view(),
        name="career_update",
    ),
    path(
        "admin-panel/careers/<int:pk>/delete/",
        CareerPathDeleteView.as_view(),
        name="career_delete",
    ),
    path(
        "admin-panel/questions/new/",
        QuestionCreateView.as_view(),
        name="question_create",
    ),
    path(
        "admin-panel/questions/<int:pk>/edit/",
        QuestionUpdateView.as_view(),
        name="question_update",
    ),
    path(
        "admin-panel/questions/<int:pk>/delete/",
        QuestionDeleteView.as_view(),
        name="question_delete",
    ),
    path("quiz/", QuizTakeView.as_view(), name="quiz_take"),
    path("quiz/results/<int:pk>/", QuizResultView.as_view(), name="quiz_result"),
    path(
        "quiz/results/<int:pk>/delete/",
        QuizAttemptDeleteView.as_view(),
        name="attempt_delete",
    ),
    path("explore/", CareerExploreListView.as_view(), name="explore_list"),
    path("explore/<int:pk>/", CareerExploreDetailView.as_view(), name="explore_detail"),
    path("skills/assess/", SkillAssessmentSelectView.as_view(), name="skill_select"),
    path(
        "skills/assess/<int:career_pk>/",
        SkillAssessmentTakeView.as_view(),
        name="skill_assess",
    ),
    path(
        "skills/results/<int:pk>/",
        SkillAssessmentResultView.as_view(),
        name="skill_result",
    ),
    path(
        "skills/results/<int:pk>/delete/",
        SkillAssessmentDeleteView.as_view(),
        name="skill_delete",
    ),
    path("feedback/", FeedbackSurveyCreateView.as_view(), name="feedback_create"),
]
