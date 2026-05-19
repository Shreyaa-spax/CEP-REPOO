"""fix_templates.py — Update all templates to use the | file_url Jinja2 filter."""
import re
import os

templates_dir = os.path.join(os.path.dirname(__file__), 'templates')

# Replacement patterns:
# 1. url_for('main.serve_file', file_id=X)  ->  X | file_url
p_serve = re.compile(r"url_for\('main\.serve_file',\s*file_id=([\w\.]+)\)")

# 2. Inline campaign ternary:
#    url_for('static', filename='img/' + campaign.image_file) if campaign.image_file == 'default_campaign.jpg' else url_for('main.serve_file', file_id=campaign.image_file)
#    -> campaign.image_file | file_url
p_campaign_ternary = re.compile(
    r"url_for\('static',\s*filename='img/'\s*\+\s*campaign\.image_file\)"
    r"\s*if\s*campaign\.image_file\s*==\s*'default_campaign\.jpg'"
    r"\s*else\s*url_for\('main\.serve_file',\s*file_id=campaign\.image_file\)"
)

changed = []
for fname in os.listdir(templates_dir):
    if not fname.endswith('.html'):
        continue
    path = os.path.join(templates_dir, fname)
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()
    orig = content

    # Apply campaign ternary replacement first (more specific)
    content = p_campaign_ternary.sub('campaign.image_file | file_url', content)

    # Apply generic serve_file replacement
    content = p_serve.sub(lambda m: f'{m.group(1)} | file_url', content)

    if content != orig:
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        changed.append(fname)

print(f'Updated {len(changed)} template(s):')
for f in changed:
    print(f'  - {f}')
print('Done.')
