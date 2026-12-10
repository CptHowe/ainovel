from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import DomainError
from app.models import (
    StyleAsset,
    StyleAssetComponent,
    StyleAssetVersion,
    StyleEvaluation,
)
from app.schemas.style import (
    AssetPatch,
    BlendCreate,
    StyleGuideImport,
    StyleProfile,
    StyleSnippet,
    StyleStats,
)
from app.style.blender import blend_style
from app.style.renderer import render_style_guide


def get_asset_or_404(db: Session, asset_id: str) -> StyleAsset:
    asset = db.get(StyleAsset, asset_id)
    if asset is None:
        raise DomainError("asset_not_found", "风格资产不存在", 404)
    return asset


def current_version(db: Session, asset: StyleAsset) -> StyleAssetVersion:
    if not asset.current_version_id:
        raise DomainError("asset_version_missing", "资产没有当前版本", 409)
    version = db.get(StyleAssetVersion, asset.current_version_id)
    if version is None:
        raise DomainError("asset_version_missing", "资产当前版本缺失", 409)
    return version


def list_assets(db: Session, project_id: str) -> list[StyleAsset]:
    return list(
        db.scalars(
            select(StyleAsset)
            .where(StyleAsset.project_id == project_id)
            .order_by(StyleAsset.created_at.desc())
        ).all()
    )


def update_asset(db: Session, asset: StyleAsset, payload: AssetPatch) -> StyleAssetVersion:
    version = current_version(db, asset)
    if version.version != payload.base_version:
        raise DomainError(
            "version_conflict", "资产已被修改，请刷新", 409, {"current_version": version.version}
        )
    profile = StyleProfile.model_validate(version.profile_json)
    stats = StyleStats.model_validate(version.stats_json)
    snippets = [StyleSnippet.model_validate(item) for item in version.snippets_json]
    if payload.summary is not None:
        profile.summary = payload.summary
    if payload.narrative_rules is not None:
        profile.rules_do = payload.narrative_rules[:12]
    if payload.anti_patterns is not None:
        profile.rules_dont = payload.anti_patterns[:12]
    if payload.banned_phrases is not None:
        profile.banned_phrases = payload.banned_phrases[:30]
    if payload.lexicon is not None:
        profile.lexicon = payload.lexicon[:20]
    if payload.snippet_indexes is not None:
        snippets = [snippets[index] for index in payload.snippet_indexes if 0 <= index < len(snippets)]
    if payload.name is not None:
        asset.name = payload.name
    if payload.status is not None:
        asset.status = payload.status
    new_number = version.version + 1
    guide = render_style_guide(asset.id, new_number, asset.name, stats, profile, snippets)
    new_version = StyleAssetVersion(
        asset_id=asset.id,
        version=new_number,
        stats_json=stats.model_dump(),
        profile_json=profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[item.model_dump() for item in snippets],
        confidence=version.confidence,
        note=payload.note,
    )
    db.add(new_version)
    db.flush()
    asset.current_version_id = new_version.id
    db.commit()
    db.refresh(new_version)
    return new_version


def delete_asset(db: Session, asset: StyleAsset) -> None:
    used = db.scalar(
        select(StyleAssetComponent.id).where(StyleAssetComponent.component_asset_id == asset.id)
    )
    if used:
        raise DomainError("asset_in_use", "资产被混合资产引用", 409)
    evaluated = db.scalar(select(StyleEvaluation.id).where(StyleEvaluation.asset_id == asset.id))
    if evaluated:
        raise DomainError("asset_has_evaluations", "资产存在评测记录", 409)
    db.delete(asset)
    db.commit()


def create_blend(db: Session, project_id: str, payload: BlendCreate) -> StyleAsset:
    ids = [item.asset_id for item in payload.components]
    if len(ids) != len(set(ids)):
        raise DomainError("duplicate_component", "混合组件不能重复", 422)
    assets = [get_asset_or_404(db, asset_id) for asset_id in ids]
    for asset in assets:
        if asset.project_id != project_id or asset.kind != "source":
            raise DomainError("invalid_component", "只能混合同项目的来源资产", 422)
    total = sum(item.weight for item in payload.components)
    components = []
    for item, asset in zip(payload.components, assets, strict=True):
        version = current_version(db, asset)
        components.append(
            (
                (
                    StyleProfile.model_validate(version.profile_json),
                    StyleStats.model_validate(version.stats_json),
                    [StyleSnippet.model_validate(snippet) for snippet in version.snippets_json],
                ),
                item.weight / total,
            )
        )
    result = blend_style(payload.name, components)
    asset = StyleAsset(
        project_id=project_id,
        name=payload.name,
        kind="blend",
        status="active",
    )
    db.add(asset)
    db.flush()
    guide = render_style_guide(
        asset.id, 1, payload.name, result.stats, result.profile, result.snippets
    )
    version = StyleAssetVersion(
        asset_id=asset.id,
        version=1,
        stats_json=result.stats.model_dump(),
        profile_json=result.profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[item.model_dump() for item in result.snippets],
        confidence=result.confidence,
        note="加权混合",
    )
    db.add(version)
    db.flush()
    asset.current_version_id = version.id
    for item, component_asset in zip(payload.components, assets, strict=True):
        db.add(
            StyleAssetComponent(
                asset_id=asset.id,
                component_asset_id=component_asset.id,
                weight=item.weight / total,
            )
        )
    db.commit()
    db.refresh(asset)
    return asset


def import_asset(db: Session, project_id: str, payload: StyleGuideImport) -> StyleAsset:
    guide = payload.style_guide
    asset = StyleAsset(
        project_id=project_id,
        name=payload.name,
        kind="imported",
        status="active",
    )
    db.add(asset)
    db.flush()
    profile = StyleProfile(
        summary=guide.summary,
        rules_do=guide.narrative_rules,
        rules_dont=guide.anti_patterns,
        lexicon=guide.lexicon,
        banned_phrases=guide.banned_phrases,
        confidence="low",
    )
    version = StyleAssetVersion(
        asset_id=asset.id,
        version=1,
        stats_json=StyleStats().model_dump(),
        profile_json=profile.model_dump(),
        style_guide_json=guide.model_dump(mode="json"),
        snippets_json=[],
        confidence="low",
        note="外部导入",
    )
    db.add(version)
    db.flush()
    asset.current_version_id = version.id
    db.commit()
    db.refresh(asset)
    return asset
