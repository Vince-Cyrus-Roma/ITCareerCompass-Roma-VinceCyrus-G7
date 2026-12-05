from collections import Counter, defaultdict

from .models import FeedbackSurvey, QuizAttempt, SkillAssessment, SkillRating


def _build_with_pandas(pd, attempt_rows, rating_rows, survey_rows):
    career_stats = []
    if attempt_rows:
        df_attempts = pd.DataFrame(attempt_rows)
        df_valid = df_attempts.dropna(subset=["top_career__name"])
        if not df_valid.empty:
            grouped = (
                df_valid.groupby("top_career__name", as_index=False)
                .agg(count=("id", "count"))
                .sort_values(by=["count", "top_career__name"], ascending=[False, True])
            )
            valid_total = int(grouped["count"].sum())
            for _, row in grouped.iterrows():
                count = int(row["count"])
                career_stats.append(
                    {
                        "career_name": row["top_career__name"],
                        "count": count,
                        "percentage": round((count / valid_total) * 100, 1)
                        if valid_total
                        else 0.0,
                    }
                )

    skill_gaps = []
    if rating_rows:
        df_ratings = pd.DataFrame(rating_rows)
        df_ratings["gap"] = (
            df_ratings["skill__target_level"] - df_ratings["rating"]
        ).clip(lower=0)
        grouped_skills = (
            df_ratings.groupby(
                ["skill__career_path__name", "skill__name"], as_index=False
            )
            .agg(
                avg_rating=("rating", "mean"),
                target_level=("skill__target_level", "mean"),
                avg_gap=("gap", "mean"),
                responses=("rating", "count"),
            )
            .sort_values(
                by=["avg_gap", "responses", "skill__name"],
                ascending=[False, False, True],
            )
        )
        for _, row in grouped_skills.iterrows():
            skill_gaps.append(
                {
                    "career_name": row["skill__career_path__name"],
                    "skill_name": row["skill__name"],
                    "avg_rating": round(float(row["avg_rating"]), 2),
                    "target_level": round(float(row["target_level"]), 1),
                    "avg_gap": round(float(row["avg_gap"]), 2),
                    "responses": int(row["responses"]),
                }
            )

    survey_summary = {
        "total_responses": len(survey_rows),
        "avg_overall": 0.0,
        "avg_helpfulness": 0.0,
        "avg_ease_of_use": 0.0,
        "distribution": [0, 0, 0, 0, 0],
    }
    if survey_rows:
        df_survey = pd.DataFrame(survey_rows)
        survey_summary["avg_overall"] = round(
            float(df_survey["overall_rating"].mean()), 2
        )
        survey_summary["avg_helpfulness"] = round(
            float(df_survey["quiz_helpfulness"].mean()), 2
        )
        survey_summary["avg_ease_of_use"] = round(
            float(df_survey["ease_of_use"].mean()), 2
        )
        counts_by_rating = df_survey["overall_rating"].value_counts().to_dict()
        survey_summary["distribution"] = [
            int(counts_by_rating.get(score, 0)) for score in range(1, 6)
        ]

    return career_stats, skill_gaps, survey_summary


def _build_with_python(attempt_rows, rating_rows, survey_rows):
    valid_careers = [
        row["top_career__name"] for row in attempt_rows if row["top_career__name"]
    ]
    career_counts = Counter(valid_careers)
    valid_total = len(valid_careers)
    career_stats = [
        {
            "career_name": name,
            "count": count,
            "percentage": round((count / valid_total) * 100, 1) if valid_total else 0.0,
        }
        for name, count in sorted(
            career_counts.items(), key=lambda item: (-item[1], item[0])
        )
    ]

    grouped_skills = defaultdict(list)
    for row in rating_rows:
        key = (row["skill__career_path__name"], row["skill__name"])
        gap = max(0, row["skill__target_level"] - row["rating"])
        grouped_skills[key].append(
            (row["rating"], row["skill__target_level"], gap)
        )

    skill_gaps = []
    for (career_name, skill_name), entries in grouped_skills.items():
        n = len(entries)
        avg_rating = sum(e[0] for e in entries) / n
        target_level = sum(e[1] for e in entries) / n
        avg_gap = sum(e[2] for e in entries) / n
        skill_gaps.append(
            {
                "career_name": career_name,
                "skill_name": skill_name,
                "avg_rating": round(avg_rating, 2),
                "target_level": round(target_level, 1),
                "avg_gap": round(avg_gap, 2),
                "responses": n,
            }
        )
    skill_gaps.sort(
        key=lambda item: (-item["avg_gap"], -item["responses"], item["skill_name"])
    )

    total_surveys = len(survey_rows)
    survey_summary = {
        "total_responses": total_surveys,
        "avg_overall": 0.0,
        "avg_helpfulness": 0.0,
        "avg_ease_of_use": 0.0,
        "distribution": [0, 0, 0, 0, 0],
    }
    if survey_rows:
        survey_summary["avg_overall"] = round(
            sum(r["overall_rating"] for r in survey_rows) / total_surveys, 2
        )
        survey_summary["avg_helpfulness"] = round(
            sum(r["quiz_helpfulness"] for r in survey_rows) / total_surveys, 2
        )
        survey_summary["avg_ease_of_use"] = round(
            sum(r["ease_of_use"] for r in survey_rows) / total_surveys, 2
        )
        dist = Counter(r["overall_rating"] for r in survey_rows)
        survey_summary["distribution"] = [dist.get(score, 0) for score in range(1, 6)]

    return career_stats, skill_gaps, survey_summary


def build_analytics_summary():
    """Clean, group, and analyze quiz attempts, skill gaps, and survey feedback using Pandas."""
    attempt_rows = list(
        QuizAttempt.objects.select_related("top_career").values(
            "id", "top_career__name", "created_at"
        )
    )
    total_attempts = len(attempt_rows)
    total_assessments = SkillAssessment.objects.count()
    rating_rows = list(
        SkillRating.objects.select_related("skill__career_path").values(
            "skill__name",
            "skill__career_path__name",
            "skill__target_level",
            "rating",
        )
    )
    survey_rows = list(
        FeedbackSurvey.objects.values(
            "overall_rating", "quiz_helpfulness", "ease_of_use"
        )
    )
    total_surveys = len(survey_rows)

    try:
        import pandas as pd

        career_stats, skill_gaps, survey_summary = _build_with_pandas(
            pd, attempt_rows, rating_rows, survey_rows
        )
    except (ImportError, OSError):
        # Fallback if native pandas C extensions are blocked by OS policy
        career_stats, skill_gaps, survey_summary = _build_with_python(
            attempt_rows, rating_rows, survey_rows
        )

    recent_comments = list(
        FeedbackSurvey.objects.select_related("user")
        .exclude(comments="")
        .order_by("-created_at")[:10]
    )
    top_gap_items = [item for item in skill_gaps if item["avg_gap"] > 0][:8]

    return {
        "total_attempts": total_attempts,
        "total_assessments": total_assessments,
        "total_surveys": total_surveys,
        "career_stats": career_stats,
        "skill_gaps": skill_gaps,
        "survey_summary": survey_summary,
        "recent_comments": recent_comments,
        "chart_data": {
            "careers": {
                "labels": [c["career_name"] for c in career_stats],
                "counts": [c["count"] for c in career_stats],
            },
            "skill_gaps": {
                "labels": [
                    f"{g['skill_name']} ({g['career_name']})" for g in top_gap_items
                ],
                "gaps": [g["avg_gap"] for g in top_gap_items],
            },
            "survey": {
                "labels": ["1 Star", "2 Stars", "3 Stars", "4 Stars", "5 Stars"],
                "counts": survey_summary["distribution"],
            },
        },
    }
