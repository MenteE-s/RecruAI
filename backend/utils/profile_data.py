"""Shape a user's profile rows the way the embedding builder expects.

Shared by the profile API and the background embedding refresh so both read
the same fields.
"""


def assemble_profile_data(user):
    name = user.name or ""
    name_parts = name.split(" ", 1)
    first_name = name_parts[0] if name_parts else user.name or ""
    last_name = name_parts[1] if len(name_parts) > 1 else ""

    # Imported here: models package imports are heavy and this module is
    # imported during app setup for the refresh hooks.
    from ..models import (
        Award, Certification, CourseTraining, Education, Experience,
        KeyAchievement, Language, Patent, ProfessionalMembership,
        ProfileSection, Project, Publication, Skill, VolunteerExperience,
    )

    about = ""
    summary = ""
    for sec in ProfileSection.query.filter_by(user_id=user.id).all():
        sec_data = sec.to_dict()
        st = sec_data.get("section_type", "")
        sd = sec_data.get("section_data", {})
        if st == "about":
            about = sd.get("about", sd.get("content", "")) if isinstance(sd, dict) else str(sd)
        elif st == "summary":
            summary = sd.get("summary", sd.get("content", "")) if isinstance(sd, dict) else str(sd)

    return {
        "first_name": first_name,
        "last_name": last_name,
        "about": about,
        "summary": summary,
        "skills": [skill.to_dict() for skill in Skill.query.filter_by(user_id=user.id).all()],
        "experiences": [exp.to_dict() for exp in Experience.query.filter_by(user_id=user.id).all()],
        "educations": [edu.to_dict() for edu in Education.query.filter_by(user_id=user.id).all()],
        "projects": [proj.to_dict() for proj in Project.query.filter_by(user_id=user.id).all()],
        "certifications": [c.to_dict() for c in Certification.query.filter_by(user_id=user.id).all()],
        "publications": [p.to_dict() for p in Publication.query.filter_by(user_id=user.id).all()],
        "awards": [a.to_dict() for a in Award.query.filter_by(user_id=user.id).all()],
        "languages": [lang.to_dict() for lang in Language.query.filter_by(user_id=user.id).all()],
        "volunteer_experiences": [v.to_dict() for v in VolunteerExperience.query.filter_by(user_id=user.id).all()],
        "course_trainings": [c.to_dict() for c in CourseTraining.query.filter_by(user_id=user.id).all()],
        "key_achievements": [k.to_dict() for k in KeyAchievement.query.filter_by(user_id=user.id).all()],
        "professional_memberships": [m.to_dict() for m in ProfessionalMembership.query.filter_by(user_id=user.id).all()],
        "patents": [p.to_dict() for p in Patent.query.filter_by(user_id=user.id).all()],
    }
