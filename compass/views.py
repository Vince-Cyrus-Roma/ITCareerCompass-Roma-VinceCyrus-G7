from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db import IntegrityError, transaction 
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView, DetailView

from accounts.models import CustomUser

from .analytics import build_analytics_summary
from .forms import (
    CareerPathForm,
    CareerSkillFormSet,
    LearningResourceFormSet,
    FeedbackSurveyForm,
    QuizChoiceCreateFormSet,
    QuizChoiceEditFormSet,
    QuizQuestionForm,
    QuizTakeForm,
    SkillAssessmentForm,
    calculate_career_breakdown
)
from .models import (
    CareerPath,
    FeedbackSurvey,
    QuizAnswer,
    QuizAttempt,
    QuizQuestion,
    SkillAssessment,
    SkillRating,
)


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_admin_role


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "dashboard/home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user_attempts = QuizAttempt.objects.filter(
            user=self.request.user
        ).select_related("top_career")
        context["member_count"] = CustomUser.objects.count()
        context["is_admin"] = self.request.user.is_admin_role
        context["active_question_count"] = QuizQuestion.objects.filter(
            is_active=True, choices__isnull=False
        ).distinct().count()
        context["user_attempts"] = user_attempts
        context["latest_attempt"] = user_attempts.first()
        context["attempt_count"] = user_attempts.count()
        context["skill_assessments"] = SkillAssessment.objects.filter(
            user=self.request.user
        ).select_related("career_path")
        context["feedback_count"] = FeedbackSurvey.objects.filter(
            user=self.request.user
        ).count()
        return context


class AdminPanelView(AdminRequiredMixin, TemplateView):
    template_name = "dashboard/admin_panel.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        career_paths = CareerPath.objects.annotate(
            choice_count=Count("choices", distinct=True),
            attempt_count=Count("top_attempts", distinct=True),
            skill_count=Count("skills", distinct=True),
            resource_count=Count("resources", distinct=True),
        ).order_by("name")
        questions = (
            QuizQuestion.objects.select_related("created_by")
            .prefetch_related("choices__career_path")
            .all()
        )
        context.update(
            {
                "career_paths": career_paths,
                "questions": questions,
                "career_count": career_paths.count(),
                "question_count": questions.count(),
                "active_question_count": questions.filter(is_active=True).count(),
                "attempt_count": QuizAttempt.objects.count(),
                "student_count": CustomUser.objects.filter(
                    role=CustomUser.Role.STUDENT
                ).count(),
                "recent_attempts": QuizAttempt.objects.select_related("user", "top_career")[:10],
            }
        )
        return context


class CareerPathCreateView(AdminRequiredMixin, SuccessMessageMixin, CreateView):
    model = CareerPath
    form_class = CareerPathForm
    template_name = "compass/career_form.html"
    success_url = reverse_lazy("admin_panel")
    success_message = "Career path created."


class CareerPathUpdateView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    model = CareerPath
    form_class = CareerPathForm
    template_name = "compass/career_form.html"
    success_url = reverse_lazy("admin_panel")
    success_message = "Career path updated."


class CareerPathDeleteView(AdminRequiredMixin, DeleteView):
    model = CareerPath
    template_name = "compass/career_confirm_delete.html"
    success_url = reverse_lazy("admin_panel")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        career_name = self.object.name
        try:
            self.object.delete()
            messages.success(request, f'Career path "{career_name}" deleted.')
        except ProtectedError:
            messages.error(
                request,
                f'Cannot delete "{career_name}" because quiz choices still reference it.',
            )
        return redirect(self.success_url)


class BaseQuestionManageView(AdminRequiredMixin, View):
    template_name = "compass/question_form.html"

    def render_forms(self, request, form, formset, question=None):
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "formset": formset,
                "question": question,
                "has_career_paths": CareerPath.objects.exists(),
            },
        )

    def save_forms(self, request, form, formset, is_create=False):
        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    question = form.save(commit=False)
                    if is_create:
                        question.created_by = request.user
                    question.save()
                    formset.instance = question
                    formset.save()
            except ProtectedError:
                messages.error(
                    request,
                    "A choice that students already answered cannot be removed. "
                    "Edit its text instead, or mark the question Inactive.",
                )
                return False
            action = "created" if is_create else "updated"
            messages.success(request, f"Quiz question {action}.")
            return True
        messages.error(request, "Please fix the errors below before saving.")
        return False


class QuestionCreateView(BaseQuestionManageView):
    def get(self, request):
        form = QuizQuestionForm()
        formset = QuizChoiceCreateFormSet()
        return self.render_forms(request, form, formset)

    def post(self, request):
        form = QuizQuestionForm(request.POST)
        formset = QuizChoiceCreateFormSet(request.POST)
        if self.save_forms(request, form, formset, is_create=True):
            return redirect("admin_panel")
        return self.render_forms(request, form, formset)


class QuestionUpdateView(BaseQuestionManageView):
    def get(self, request, pk):
        question = get_object_or_404(QuizQuestion, pk=pk)
        form = QuizQuestionForm(instance=question)
        formset = QuizChoiceEditFormSet(instance=question)
        return self.render_forms(request, form, formset, question=question)

    def post(self, request, pk):
        question = get_object_or_404(QuizQuestion, pk=pk)
        form = QuizQuestionForm(request.POST, instance=question)
        formset = QuizChoiceEditFormSet(request.POST, instance=question)
        if self.save_forms(request, form, formset, is_create=False):
            return redirect("admin_panel")
        return self.render_forms(request, form, formset, question=question)


class QuestionDeleteView(AdminRequiredMixin, DeleteView):
    model = QuizQuestion
    template_name = "compass/question_confirm_delete.html"
    success_url = reverse_lazy("admin_panel")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        try:
            self.object.delete()
        except ProtectedError:
            messages.error(
                request,
                "This question already has student answers, so it cannot be "
                "deleted. Mark it Inactive instead.",
            )
            return redirect(self.success_url)
        messages.success(request, "Quiz question deleted.")
        return redirect(self.success_url)


class StudentRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return not self.request.user.is_admin_role

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(self.request, "Only Students can access this feature.")
            return redirect("dashboard")
        return super().handle_no_permission() 


class QuizTakeView(StudentRequiredMixin, View):
    template_name = "compass/quiz_take.html"

    def get_questions(self):
        return (
            QuizQuestion.objects.filter(is_active=True, choices__isnull=False)
            .distinct()
            .prefetch_related("choices")
        )

    def get(self, request):
        questions = list(self.get_questions())
        if not questions:
            messages.warning(request, "The quiz has no questions yet. Please check back later.")
            return redirect("dashboard")
        form = QuizTakeForm(questions=questions)
        return render(request, self.template_name, {"form": form})

    def post(self, request):
        questions = list(self.get_questions())
        if not questions:
            messages.warning(request, "The quiz has no question yet. Please come back later.")
            return redirect("dashboard")
        
        form = QuizTakeForm(request.POST, questions=questions)
        if form.is_valid():
            pairs = form.get_selected_pairs()
            with transaction.atomic():
                attempt = QuizAttempt.objects.create(user=request.user)
                QuizAnswer.objects.bulk_create(
                    [
                        QuizAnswer(attempt=attempt, question=q, choice=c)
                        for q, c in pairs
                    ]
                )
                top_career, _ = calculate_career_breakdown(
                    [c for _, c in pairs]
                )
                attempt.top_career = top_career
                attempt.save()
            messages.success(request, "Quiz submitted! Here are your results.")
            return redirect("quiz_result", pk=attempt.pk)
        messages.error(request, "Please answer every question before submitting.")
        return render(request, self.template_name, {"form": form})

class QuizResultView(LoginRequiredMixin, DetailView):
    model = QuizAttempt
    template_name = "compass/quiz_result.html"
    context_object_name = "attempt"

    def get_queryset(self):
        qs = QuizAttempt.objects.select_related("user", "top_career")
        if self.request.user.is_admin_role:
            return qs
        return qs.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        answers = list(
            self.object.answers.select_related("question", "choice__career_path")
            .order_by("question__order", "question__id")
        )
        _, breakdown = calculate_career_breakdown([a.choice for a in answers])
        # ISS-01: when careers tie for first place, show all of them.
        top_count = breakdown[0]["count"] if breakdown else 0
        context["top_careers"] = [
            row["career"] for row in breakdown if row["count"] == top_count
        ] if top_count else []
        context["answers"] = answers
        context["breakdown"] = breakdown
        return context

class QuizAttemptDeleteView(LoginRequiredMixin, DeleteView):
    model = QuizAttempt
    template_name = "compass/attempt_confirm_delete.html"
    success_url = reverse_lazy("dashboard")

    def get_queryset(self):
        return QuizAttempt.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Quiz attempt deleted.")
        return super().form_valid(form)


class CareerExploreListView(LoginRequiredMixin, TemplateView):
    template_name = "compass/explore_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        careers = CareerPath.objects.prefetch_related("skills", "resources").order_by("name")
        latest_attempt = (
            QuizAttempt.objects.filter(user=self.request.user)
            .select_related("top_career")
            .first()
        )
        context["careers"] = careers
        context["top_career_id"] = latest_attempt.top_career_id if latest_attempt else None
        return context


class CareerExploreDetailView(LoginRequiredMixin, DetailView):
    model = CareerPath
    template_name = "compass/explore_detail.html"
    context_object_name = "career"

    def get_queryset(self):
        return CareerPath.objects.prefetch_related("skills", "resources")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["job_roles"] = self.object.get_job_roles_list()
        context["skills"] = self.object.skills.all()
        context["resources"] = self.object.resources.all()
        return context


class SkillAssessmentSelectView(StudentRequiredMixin, TemplateView):
    template_name = "compass/skill_select.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        careers = CareerPath.objects.annotate(
            skill_count=Count("skills", distinct=True)
        ).order_by("name")
        latest_attempt = (
            QuizAttempt.objects.filter(user=self.request.user)
            .select_related("top_career")
            .first()
        )
        context["careers"] = careers
        context["top_career_id"] = latest_attempt.top_career_id if latest_attempt else None
        return context


class SkillAssessmentTakeView(StudentRequiredMixin, View):
    template_name = "compass/skill_assess.html"

    def get_career_and_skills(self, career_pk):
        career = get_object_or_404(CareerPath, pk=career_pk)
        skills = list(career.skills.all())
        return career, skills

    def get(self, request, career_pk):
        career, skills = self.get_career_and_skills(career_pk)
        if not skills:
            messages.warning(
                request,
                f"{career.name} has no skills configured yet. Please choose another career.",
            )
            return redirect("skill_select")
        form = SkillAssessmentForm(skills=skills)
        return render(
            request,
            self.template_name,
            {"career": career, "form": form},
        )

    def post(self, request, career_pk):
        career, skills = self.get_career_and_skills(career_pk)
        if not skills:
            messages.warning(
                request,
                f"{career.name} has no skills configured yet. Please choose another career.",
            )
            return redirect("skill_select")

        form = SkillAssessmentForm(request.POST, skills=skills)
        if form.is_valid():
            ratings = form.get_skill_ratings()
            with transaction.atomic():
                assessment = SkillAssessment.objects.create(
                    user=request.user, career_path=career
                )
                SkillRating.objects.bulk_create(
                    [
                        SkillRating(assessment=assessment, skill=skill, rating=score)
                        for skill, score in ratings
                    ]
                )
            messages.success(
                request, f"Skills assessment saved for {career.name}."
            )
            return redirect("skill_result", pk=assessment.pk)

        messages.error(request, "Please rate every skill before submitting.")
        return render(
            request,
            self.template_name,
            {"career": career, "form": form},
        )


class SkillAssessmentResultView(LoginRequiredMixin, DetailView):
    model = SkillAssessment
    template_name = "compass/skill_result.html"
    context_object_name = "assessment"

    def get_queryset(self):
        qs = SkillAssessment.objects.select_related("user", "career_path").prefetch_related(
            "career_path__resources"
        )
        if self.request.user.is_admin_role:
            return qs
        return qs.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        ratings = list(
            self.object.ratings.select_related("skill").order_by("skill__id")
        )
        skill_rows = []
        total_rating = 0
        total_target = 0
        gap_count = 0
        for item in ratings:
            gap = max(0, item.skill.target_level - item.rating)
            total_rating += item.rating
            total_target += item.skill.target_level
            if gap == 0:
                status = "Met / Exceeded"
                badge_class = "bg-success"
            elif gap == 1:
                status = "Minor Gap"
                badge_class = "bg-warning text-dark"
                gap_count += 1
            else:
                status = "Needs Focus"
                badge_class = "bg-danger"
                gap_count += 1
            skill_rows.append(
                {
                    "skill": item.skill,
                    "rating": item.rating,
                    "target_level": item.skill.target_level,
                    "gap": gap,
                    "status": status,
                    "badge_class": badge_class,
                }
            )
        readiness = (
            min(100, round((total_rating / total_target) * 100, 1))
            if total_target
            else 0.0
        )
        context["skill_rows"] = skill_rows
        context["readiness_percent"] = readiness
        context["gap_count"] = gap_count
        context["resources"] = self.object.career_path.resources.all()
        return context


class SkillAssessmentDeleteView(LoginRequiredMixin, DeleteView):
    model = SkillAssessment
    template_name = "compass/skill_confirm_delete.html"
    success_url = reverse_lazy("dashboard")

    def get_queryset(self):
        return SkillAssessment.objects.filter(user=self.request.user)

    def form_valid(self, form):
        messages.success(self.request, "Skill assessment deleted.")
        return super().form_valid(form)


class FeedbackSurveyCreateView(StudentRequiredMixin, SuccessMessageMixin, CreateView):
    model = FeedbackSurvey
    form_class = FeedbackSurveyForm
    template_name = "compass/feedback_form.html"
    success_url = reverse_lazy("dashboard")
    success_message = "Thank you for your feedback!"

    def get_existing_feedback(self):
        return FeedbackSurvey.objects.filter(user=self.request.user).first()

    def get(self, request, *args, **kwargs):
        if self.get_existing_feedback():
            messages.info(request, "You have already submitted your feedback survey.")
            return redirect(self.success_url)
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if self.get_existing_feedback():
            messages.info(request, "You have already submitted your feedback survey.")
            return redirect(self.success_url)
        return super().post(request, *args, **kwargs)


    def form_valid(self, form):
        form.instance.user = self.request.user
        try:
            return super().form_valid(form)
        except IntegrityError:
            messages.info(self.request, "You have already submitted your feedback survey.")
            return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["existing_feedback"] = self.get_existing_feedback()
        context["past_feedback"] = FeedbackSurvey.objects.filter(
            user=self.request.user
        )[:5]
        return context


class AnalyticsDashboardView(AdminRequiredMixin, TemplateView):
    template_name = "compass/analytics_dashboard.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(build_analytics_summary())
        return context


class CareerContentView(AdminRequiredMixin, View):
    """Admin page to add, edit, and remove a career's skills and learning resources."""

    template_name = "compass/career_content.html"

    def render_page(self, request, career, skill_formset, resource_formset):
        return render(
            request,
            self.template_name,
            {
                "career": career,
                "skill_formset": skill_formset,
                "resource_formset": resource_formset,
            },
        )

    def fresh_formsets(self, career):
        return (
            CareerSkillFormSet(instance=career, prefix="skills"),
            LearningResourceFormSet(instance=career, prefix="resources"),
        )

    def get(self, request, pk):
        career = get_object_or_404(CareerPath, pk=pk)
        skill_formset, resource_formset = self.fresh_formsets(career)
        return self.render_page(request, career, skill_formset, resource_formset)

    def post(self, request, pk):
        career = get_object_or_404(CareerPath, pk=pk)
        skill_formset = CareerSkillFormSet(
            request.POST, instance=career, prefix="skills"
        )
        resource_formset = LearningResourceFormSet(
            request.POST, instance=career, prefix="resources"
        )
        if skill_formset.is_valid() and resource_formset.is_valid():
            try:
                with transaction.atomic():
                    skill_formset.save()
                    resource_formset.save()
            except ProtectedError:
                messages.error(
                    request,
                    "A skill that students already rated cannot be removed. "
                    "Edit it instead.",
                )
                skill_formset, resource_formset = self.fresh_formsets(career)
                return self.render_page(
                    request, career, skill_formset, resource_formset
                )
            messages.success(
                request, f'Skills and resources for "{career.name}" saved.'
            )
            return redirect("admin_panel")

        messages.error(request, "Please fix the errors below before saving.")
        return self.render_page(request, career, skill_formset, resource_formset)