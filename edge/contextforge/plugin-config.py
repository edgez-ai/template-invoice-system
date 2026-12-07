"""Package the upstream plugin catalog without activating sample policies."""
from pathlib import Path
import yaml

config = yaml.safe_load(Path('/app/plugins/config.yaml').read_text())
assert config.get('plugins'), 'Expected the pinned upstream plugin catalog'
for plugin in config['plugins']:
    plugin['mode'] = 'disabled'
Path('/app/edgez-plugins.yaml').write_text(yaml.safe_dump(config, sort_keys=False))
