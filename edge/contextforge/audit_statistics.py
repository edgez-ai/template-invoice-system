"""Server-scoped execution audit and retained metrics, without request payloads."""
import logging
import math
import os
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Query, Request, Response
from sqlalchemy import and_, or_, select, delete
from sqlalchemy.orm import Session

from mcpgateway.db import AuditTrail, SessionLocal, Server, get_db
from mcpgateway.middleware.rbac import get_current_user_with_permissions, require_permission
from mcpgateway.services.metrics_query_service import aggregate_metrics_combined

logger = logging.getLogger(__name__)
ACTION = 'edgez_tool_execution'
RETENTION_DAYS = 30


def record_execution(server_id, name, actor, success, cancelled, duration_ms):
    """Append allowlisted metadata; never accept arguments, results or errors."""
    if os.getenv('EDGEZ_EXECUTION_AUDIT_ENABLED', '').lower() != 'true' or not server_id:
        return
    try:
        duration = float(duration_ms)
        if not math.isfinite(duration) or duration < 0:
            duration = None
    except (TypeError, ValueError):
        duration = None
    try:
        with SessionLocal() as db:
            cutoff = datetime.now(timezone.utc) - timedelta(days=RETENTION_DAYS)
            # Bound cleanup per invocation; preserve unrelated native audit rows.
            expired = select(AuditTrail.id).where(AuditTrail.action == ACTION, AuditTrail.timestamp < cutoff).limit(100)
            db.execute(delete(AuditTrail).where(AuditTrail.id.in_(expired)))
            server = db.get(Server, server_id)
            db.add(AuditTrail(action=ACTION, resource_type='server', resource_id=server_id,
                resource_name=str(name)[:500], user_id=str(actor or 'unknown')[:255],
                user_email=str(actor)[:255] if actor else None, team_id=server.team_id if server else None,
                success=bool(success and not cancelled), data_classification='internal',
                context={'duration_ms':duration, 'outcome':'cancelled' if cancelled else ('success' if success else 'failed')}))
            db.commit()
    except Exception:
        # Do not log exceptions that could include SQL bindings or credentials.
        logger.error('Execution audit persistence failed; inspect gateway storage health')


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def audit_row(row):
    """Explicit projection prevents native changes/context from leaking secrets."""
    context = row.context if row.action == ACTION and isinstance(row.context, dict) else {}
    duration = context.get('duration_ms')
    if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration < 0:
        duration = None
    outcome = context.get('outcome')
    if outcome not in ('success', 'failed', 'cancelled'):
        outcome = 'success' if row.success else 'failed'
    return {'id':row.id, 'timestamp':utc(row.timestamp), 'action':row.action,
        'tool':row.resource_name if row.action == ACTION else None,
        'actor':row.user_email or row.user_id, 'outcome':outcome, 'duration_ms':duration}


def install(app):
    @app.get('/servers/{server_id}/audit-statistics')
    @require_permission('servers.read')
    @require_permission('admin.metrics')
    @require_permission('audit:read')
    async def server_audit_statistics(server_id: str, request: Request, response: Response,
        days: int = Query(7, ge=1, le=30), limit: int = Query(50, ge=1, le=100),
        before: datetime | None = None, before_id: str | None = Query(None, max_length=64),
        db: Session = Depends(get_db),
        user=Depends(get_current_user_with_permissions)):
        response.headers['Cache-Control'] = 'no-store'
        from mcpgateway.main import server_service, _enforce_scoped_resource_access
        from mcpgateway.auth_context import get_scoped_resource_access_context
        from mcpgateway.services.server_service import ServerNotFoundError
        email, teams = get_scoped_resource_access_context(request, user)
        try:
            await server_service.get_server(db, server_id, user_email=email, token_teams=teams)
        except ServerNotFoundError:
            raise HTTPException(404, 'Server not found')
        _enforce_scoped_resource_access(request, db, user, '/servers/'+server_id)
        if bool(before) != bool(before_id):
            raise HTTPException(422, 'Both cursor fields are required')
        if before:
            before = utc(before)
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        filters = [AuditTrail.resource_type == 'server', AuditTrail.resource_id == server_id,
            AuditTrail.timestamp >= cutoff]
        if teams is not None:
            filters.append(or_(AuditTrail.data_classification.is_(None), AuditTrail.data_classification != 'restricted'))
            own = and_(AuditTrail.team_id.is_(None), AuditTrail.user_email == email)
            filters.append(or_(own, AuditTrail.team_id.in_(teams)) if teams else own)
        if before:
            filters.append(or_(AuditTrail.timestamp < before,
                and_(AuditTrail.timestamp == before, AuditTrail.id < before_id)))
        rows = db.execute(select(AuditTrail).where(*filters).order_by(AuditTrail.timestamp.desc(), AuditTrail.id.desc()).limit(limit+1)).scalars().all()
        more = len(rows)>limit
        items = rows[:limit]
        cursor = {'before':utc(items[-1].timestamp), 'before_id':items[-1].id} if more else None
        metrics = aggregate_metrics_combined(db, 'server', entity_id=server_id).to_dict()
        if metrics['last_execution_time']:
            metrics['last_execution_time'] = utc(metrics['last_execution_time'])
        return {'statistics':metrics, 'events':[audit_row(row) for row in items], 'next_cursor':cursor,
            'audit_days':days, 'audit_retention_days':RETENTION_DAYS,
            'audit_enabled':os.getenv('EDGEZ_EXECUTION_AUDIT_ENABLED','').lower()=='true',
            'identity_scope':'gateway', 'statistics_scope':'retained_raw_and_hourly_rollups'}
