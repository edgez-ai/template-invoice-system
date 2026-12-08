from pathlib import Path
root=Path('/app/mcpgateway')
p=root/'main.py'
s=p.read_text();assert 'edgez_audit' not in s
p.write_text(s+'\n# Server-scoped metadata-only audit view.\nfrom mcpgateway.edgez_audit import install as install_edgez_audit\ninstall_edgez_audit(app)\n')
p=root/'services/tool_service.py';s=p.read_text()
anchor='                # Log structured message with performance tracking (using local variables)'
assert s.count(anchor)==1
s=s.replace(anchor,'''                if tool_id and server_id:
                    from mcpgateway.edgez_audit import record_execution
                    record_execution(server_id, name, app_user_email or user_email, success, cancelled, duration_ms)

'''+anchor)
p.write_text(s)
