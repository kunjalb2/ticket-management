"""Skill profile service — feature 007 (data-model.md, contracts/api.md).

Manages user skill profiles, permission checks (self, team leader, super admin),
and audit logging.
"""

from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import UserRole
from app.models.skill_profile import SkillProfile
from app.models.team_leader import TeamLeader
from app.models.user import User
from app.models.user_history import UserHistory
from app.schemas.skill_profile import SkillItem, SkillProfileIn, SkillProfileOut
from app.schemas.user_history import UserHistoryItemOut

SUPPORT_TEAM_NAME = "Support"


async def can_manage_skills(actor: User, target_user: User, db: AsyncSession) -> bool:
    """Evaluate if `actor` is authorized to view or manage `target_user`'s skills:
    1. A user can manage their own skills.
    2. Super Admin can manage any user's skills.
    3. Team Leader can manage skills for members of teams they lead.
    4. All other roles/cross-team attempts are rejected.
    """
    if actor.id == target_user.id:
        return True

    if actor.role == UserRole.super_admin:
        return True

    if actor.role == UserRole.team_leader and target_user.team_id is not None:
        result = await db.execute(
            select(TeamLeader).where(
                TeamLeader.team_id == target_user.team_id,
                TeamLeader.user_id == actor.id,
            )
        )
        if result.scalar_one_or_none() is not None:
            return True

    return False


def _format_skill_display(skill: Any) -> str:
    if isinstance(skill, dict):
        name = str(skill.get("name", ""))
        prof = skill.get("proficiency")
        return f"{name} ({prof})" if prof else name
    if isinstance(skill, SkillItem):
        return f"{skill.name} ({skill.proficiency})" if skill.proficiency else skill.name
    return str(skill)


def _get_skill_key(skill: Any) -> str:
    if isinstance(skill, dict):
        return str(skill.get("name", "")).strip().lower()
    if isinstance(skill, SkillItem):
        return skill.name.strip().lower()
    return str(skill).strip().lower()


def _get_skill_name(skill: Any) -> str:
    if isinstance(skill, dict):
        return str(skill.get("name", "")).strip()
    if isinstance(skill, SkillItem):
        return skill.name.strip()
    return str(skill).strip()


def _get_skill_proficiency(skill: Any) -> str | None:
    if isinstance(skill, dict):
        return skill.get("proficiency")
    if isinstance(skill, SkillItem):
        return skill.proficiency
    return None


def record_profile_history(
    db: AsyncSession,
    actor: User,
    target_user: User,
    old_profile: SkillProfile | None,
    new_skills: list[SkillItem],
    new_bio: str,
) -> UserHistory | None:
    """Calculate the profile delta and append a record to user_history."""
    old_skills = old_profile.skills if old_profile is not None else []
    old_bio = old_profile.bio if old_profile is not None else ""

    old_map = {_get_skill_key(s): s for s in old_skills if _get_skill_key(s)}
    new_map = {_get_skill_key(s): s for s in new_skills if _get_skill_key(s)}

    skills_added: list[str] = [
        _format_skill_display(new_map[k]) for k in new_map if k not in old_map
    ]
    skills_removed: list[str] = [
        _format_skill_display(old_map[k]) for k in old_map if k not in new_map
    ]
    skills_updated: list[str] = []

    for k in new_map:
        if k in old_map:
            old_prof = _get_skill_proficiency(old_map[k])
            new_prof = _get_skill_proficiency(new_map[k])
            if old_prof != new_prof:
                name = _get_skill_name(new_map[k])
                skills_updated.append(f"{name}: {old_prof or 'None'} -> {new_prof or 'None'}")

    bio_changed = old_bio != new_bio

    # Only record if there was an actual change
    if not (skills_added or skills_removed or skills_updated or bio_changed):
        return None

    detail = {
        "skills_added": skills_added,
        "skills_removed": skills_removed,
        "skills_updated": skills_updated,
        "bio_changed": bio_changed,
    }

    history = UserHistory(
        user_id=target_user.id,
        actor_id=actor.id,
        event_type="skill_profile_updated",
        detail=detail,
    )
    db.add(history)
    return history


async def get_profile(db: AsyncSession, user: User) -> SkillProfileOut:
    """Get current user's profile, returning empty profile if none exists."""
    result = await db.execute(
        select(SkillProfile).where(SkillProfile.user_id == user.id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        return SkillProfileOut(
            user_id=user.id,
            skills=[],
            years_experience=0,
            bio="",
            updated_at=None,
        )
    return SkillProfileOut.model_validate(profile)


async def get_user_profile(
    db: AsyncSession, actor: User, user_id: int
) -> SkillProfileOut:
    """Get profile for target user_id after evaluating permissions."""
    target_user = await db.get(User, user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if not await can_manage_skills(actor, target_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this user's skill profile",
        )

    return await get_profile(db, target_user)


async def upsert_profile(
    db: AsyncSession,
    target_user: User,
    data: SkillProfileIn,
    actor: User | None = None,
) -> SkillProfileOut:
    """Create or update a skill profile and log an audit trail entry."""
    effective_actor = actor if actor is not None else target_user

    if not await can_manage_skills(effective_actor, target_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage this user's skill profile",
        )

    result = await db.execute(
        select(SkillProfile).where(SkillProfile.user_id == target_user.id)
    )
    profile = result.scalar_one_or_none()

    # Record history delta
    record_profile_history(
        db,
        actor=effective_actor,
        target_user=target_user,
        old_profile=profile,
        new_skills=data.skills,
        new_bio=data.bio,
    )

    if profile is None:
        profile = SkillProfile(user_id=target_user.id)
        db.add(profile)

    # Persist structured JSON array
    profile.skills = [s.model_dump() for s in data.skills]
    profile.years_experience = data.years_experience
    profile.bio = data.bio

    await db.commit()
    await db.refresh(profile)
    return SkillProfileOut.model_validate(profile)


async def update_user_profile(
    db: AsyncSession, actor: User, user_id: int, data: SkillProfileIn
) -> SkillProfileOut:
    """Update profile for target user_id after evaluating permissions."""
    target_user = await db.get(User, user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    return await upsert_profile(db, target_user=target_user, data=data, actor=actor)


async def get_user_history(
    db: AsyncSession, actor: User, user_id: int
) -> list[UserHistoryItemOut]:
    """Retrieve audit trail events for a user."""
    target_user = await db.get(User, user_id)
    if target_user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if not await can_manage_skills(actor, target_user, db):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this user's activity history",
        )

    result = await db.execute(
        select(UserHistory)
        .where(UserHistory.user_id == user_id)
        .order_by(desc(UserHistory.created_at), desc(UserHistory.id))
    )
    rows = result.scalars().all()
    return [UserHistoryItemOut.model_validate(r) for r in rows]
