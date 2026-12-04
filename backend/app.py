import json
import os
import re
import shutil
import subprocess
import platform
import time
from datetime import datetime

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from PIL import Image

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'data')
STATIC_DIR = os.path.join(BASE_DIR, 'static')
ATTACH_DIR = os.path.join(DATA_DIR, 'attachments')
EVENTS_ATTACH_DIR = os.path.join(ATTACH_DIR, 'events')
BASES_FILE = os.path.join(DATA_DIR, 'bases.json')
GROWTHS_FILE = os.path.join(DATA_DIR, 'growths.json')
RESULTS_FILE = os.path.join(DATA_DIR, 'results.json')
TEMPLATES_FILE = os.path.join(DATA_DIR, 'templates.json')
IMAGE_ANNOT_FILE = os.path.join(DATA_DIR, 'image_annotations.json')
CUSTOM_OPTIONS_FILE = os.path.join(DATA_DIR, 'custom_options.json')
EVENTS_FILE = os.path.join(DATA_DIR, 'events.json')
TABLE_TEMPLATES_FILE = os.path.join(DATA_DIR, 'table_templates.json')
HISTORY_FILE = os.path.join(DATA_DIR, 'history.json')
FURNACE_FILE = os.path.join(DATA_DIR, 'furnace.json')

BASE_EXTRA_FIELDS = ['生长日期', '生长开始具体时间', '摆放位置', '生长备注']

os.makedirs(ATTACH_DIR, exist_ok=True)
os.makedirs(EVENTS_ATTACH_DIR, exist_ok=True)

app = Flask(__name__, static_folder=STATIC_DIR, static_url_path='')
CORS(app)

IMG_EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp'}

TYPE_RULES = {
    'Raman': {'data': {'.txt'}, 'process': {'.opju', '.opj', '.origin'}, 'image': IMG_EXTS},
    'SEM':   {'data': {'.txt'}, 'process': set(),                        'image': IMG_EXTS},
    'AFM':   {'data': {'.ibw'}, 'process': {'.gwy'},                      'image': IMG_EXTS},
}

def read_json(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default

def write_json(path, data):
    if os.path.exists(path):
        backup_dir = os.path.join(DATA_DIR, 'backup')
        os.makedirs(backup_dir, exist_ok=True)
        today = datetime.now().strftime('%Y%m%d')
        name = os.path.basename(path).replace('.json', '')
        backup_file = os.path.join(backup_dir, f'{name}_{today}.json')
        if not os.path.exists(backup_file):
            shutil.copy(path, backup_file)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def migrate_growth_extra_fields():
    bases_data = read_json(BASES_FILE, None)
    growths_data = read_json(GROWTHS_FILE, None)
    if bases_data is None or growths_data is None:
        return
    growths = growths_data.get('growths', [])
    bases = bases_data.get('bases', [])
    need_write_growths = False
    for g in growths:
        s3 = g.get('板块三', {}) or {}
        has_extra = any(f in s3 for f in BASE_EXTRA_FIELDS)
        if has_extra:
            for bid in (g.get('参与基底编号', []) or []):
                for b in bases:
                    if b.get('编号') == bid:
                        extra = b.setdefault('板块三附加', {})
                        for f in BASE_EXTRA_FIELDS:
                            if f in s3 and f not in extra:
                                extra[f] = s3[f]
                        break
            for f in BASE_EXTRA_FIELDS:
                if f in s3:
                    del s3[f]
                    need_write_growths = True
    write_json(BASES_FILE, bases_data)
    if need_write_growths:
        write_json(GROWTHS_FILE, growths_data)
        print(f"[迁移] 已把生长参数里的 4 项迁移到基底数据")

try:
    migrate_growth_extra_fields()
except Exception as e:
    print(f"[迁移失败] {e}")

# ============================================================
# 编辑日志（字段级 diff；已有数据无历史，自本功能上线起记录）
# ============================================================
def log_history(entity_type, entity_id, action, changes=None):
    """追加一条编辑日志。changes: [{'field','from','to'}]"""
    try:
        hist = read_json(HISTORY_FILE, [])
        hist.append({
            'time': datetime.now().isoformat(timespec='seconds'),
            'entity_type': entity_type,
            'entity_id': entity_id,
            'action': action,
            'changes': changes or [],
        })
        write_json(HISTORY_FILE, hist)  # 日志不设条数上限，全量保留
    except Exception:
        pass  # 日志失败不影响主流程

def _diff_section(old, new, prefix):
    old = old or {}
    new = new or {}
    changes = []
    for k in sorted(set(old.keys()) | set(new.keys())):
        ov = old.get(k, '')
        nv = new.get(k, '')
        if ov == nv:
            continue
        changes.append({
            'field': f'{prefix}.{k}',
            'from': '' if ov is None else str(ov),
            'to': '' if nv is None else str(nv),
        })
    return changes

def _base_changes(old, new):
    changes = []
    for k in ['编号', '基底模板']:
        if old.get(k, '') != new.get(k, ''):
            changes.append({'field': k, 'from': str(old.get(k, '')), 'to': str(new.get(k, ''))})
    for sec in ['板块一', '板块二', '板块三附加']:
        changes += _diff_section(old.get(sec), new.get(sec), sec)
    return changes

def _growth_changes(old, new):
    changes = []
    if old.get('生长编号', '') != new.get('生长编号', ''):
        changes.append({'field': '生长编号', 'from': old.get('生长编号', ''), 'to': new.get('生长编号', '')})
    if old.get('参与基底编号', []) != new.get('参与基底编号', []):
        changes.append({
            'field': '参与基底编号',
            'from': '、'.join(old.get('参与基底编号', [])),
            'to': '、'.join(new.get('参与基底编号', [])),
        })
    changes += _diff_section(old.get('板块三'), new.get('板块三'), '板块三')
    return changes

def _template_changes(old, new):
    changes = []
    if old.get('名称', '') != new.get('名称', ''):
        changes.append({'field': '名称', 'from': old.get('名称', ''), 'to': new.get('名称', '')})
    changes += _diff_section(old.get('板块一'), new.get('板块一'), '板块一')
    changes += _diff_section(old.get('板块二'), new.get('板块二'), '板块二')
    return changes

@app.route('/api/history/<entity_type>/<path:entity_id>', methods=['GET'])
def get_history(entity_type, entity_id):
    hist = read_json(HISTORY_FILE, [])
    out = [h for h in hist if h.get('entity_type') == entity_type and h.get('entity_id') == entity_id]
    out.reverse()  # 最新的在前
    return jsonify({'history': out})

# ============================================================
# 炉序设置（按设备+日期记录"首炉空跑"，按生长编号记录手动炉序）
# ============================================================
@app.route('/api/furnace', methods=['GET'])
def get_furnace_settings():
    return jsonify(read_json(FURNACE_FILE, {'skip_first': {}, 'overrides': {}}))

@app.route('/api/furnace', methods=['POST'])
def set_furnace_skip():
    body = request.json or {}
    device = body.get('device', '')
    date = body.get('date', '')
    if not device or not date:
        return jsonify({'error': 'device and date required'}), 400
    data = read_json(FURNACE_FILE, {'skip_first': {}, 'overrides': {}})
    key = f"{device}|{date}"
    if body.get('skip_first'):
        data['skip_first'][key] = True
    else:
        data['skip_first'].pop(key, None)
    write_json(FURNACE_FILE, data)
    return jsonify(data)

@app.route('/api/furnace/override', methods=['POST'])
def set_furnace_override():
    body = request.json or {}
    growth_id = body.get('growth_id', '')
    if not growth_id:
        return jsonify({'error': 'growth_id required'}), 400
    data = read_json(FURNACE_FILE, {'skip_first': {}, 'overrides': {}})
    order = body.get('order')
    if order is None or order == '':
        data['overrides'].pop(growth_id, None)
    else:
        try:
            data['overrides'][growth_id] = int(order)
        except (TypeError, ValueError):
            return jsonify({'error': 'order must be int'}), 400
    write_json(FURNACE_FILE, data)
    return jsonify(data)

@app.route('/')
def index():
    return send_from_directory(STATIC_DIR, 'index.html')

# ============================================================
# 基底 API (包含 基底模板 的读写)
# ============================================================
@app.route('/api/bases', methods=['GET'])
def get_bases():
    return jsonify(read_json(BASES_FILE, {'nextId': 1, 'bases': []}))

@app.route('/api/bases', methods=['POST'])
def add_base():
    data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    body = request.json or {}
    custom_id = (body.get('编号') or '').strip()
    if custom_id:
        new_id = custom_id
    else:
        max_num = 0
        for b in data['bases']:
            bid = b.get('编号', '') or ''
            if bid.startswith('S') and bid[1:].isdigit():
                n = int(bid[1:])
                if n > max_num:
                    max_num = n
        new_id = f"S{max_num + 1:03d}"
    duplicate = any(b.get('编号') == new_id for b in data['bases'])
    record = {
        '编号': new_id,
        '基底模板': body.get('基底模板', ''),
        '板块一': body.get('板块一', {}),
        '板块二': body.get('板块二', {}),
        '板块三附加': body.get('板块三附加', {}),
    }
    data['bases'].append(record)
    write_json(BASES_FILE, data)
    log_history('base', new_id, 'create', _base_changes({}, record))
    return jsonify({'record': record, 'duplicate': duplicate}), 201

@app.route('/api/bases/<base_id>', methods=['GET'])
def get_base(base_id):
    data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    for b in data['bases']:
        if b.get('编号') == base_id:
            return jsonify(b)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/bases/<base_id>', methods=['PUT'])
def update_base(base_id):
    data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    body = request.json or {}
    for i, b in enumerate(data['bases']):
        if b.get('编号') == base_id:
            old_record = dict(b)
            new_id = (body.get('编号') or '').strip() or base_id
            duplicate = new_id != base_id and any(x.get('编号') == new_id for x in data['bases'])
            data['bases'][i] = {
                '编号': new_id,
                '基底模板': body.get('基底模板', b.get('基底模板', '')),
                '板块一': body.get('板块一', b.get('板块一', {})),
                '板块二': body.get('板块二', b.get('板块二', {})),
                '板块三附加': body.get('板块三附加', b.get('板块三附加', {})),
            }
            write_json(BASES_FILE, data)
            changes = _base_changes(old_record, data['bases'][i])
            if changes:
                log_history('base', base_id, 'update', changes)
            return jsonify({'record': data['bases'][i], 'duplicate': duplicate})
    return jsonify({'error': 'not found'}), 404

@app.route('/api/bases/<base_id>/extra', methods=['PUT'])
def update_base_extra(base_id):
    data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    body = request.json or {}
    extra = body.get('板块三附加', {})
    for i, b in enumerate(data['bases']):
        if b.get('编号') == base_id:
            old_extra = dict(b.get('板块三附加', {}) or {})
            data['bases'][i]['板块三附加'] = extra
            write_json(BASES_FILE, data)
            changes = _diff_section(old_extra, extra, '板块三附加')
            if changes:
                log_history('base', base_id, 'update', changes)
            return jsonify(data['bases'][i])
    return jsonify({'error': 'not found'}), 404

@app.route('/api/bases/<base_id>', methods=['DELETE'])
def delete_base(base_id):
    data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    before = len(data['bases'])
    data['bases'] = [b for b in data['bases'] if b.get('编号') != base_id]
    write_json(BASES_FILE, data)
    if before != len(data['bases']):
        log_history('base', base_id, 'delete')
    return jsonify({'deleted': before - len(data['bases'])})

def _extract_num(s):
    try:
        return int(''.join(filter(str.isdigit, s)) or 0)
    except Exception:
        return 0

# ============================================================
# 模板 API
# ============================================================
@app.route('/api/templates', methods=['GET'])
def get_templates():
    return jsonify(read_json(TEMPLATES_FILE, {'templates': []}))

@app.route('/api/templates', methods=['POST'])
def add_template():
    data = read_json(TEMPLATES_FILE, {'templates': []})
    body = request.json or {}
    name = (body.get('名称') or '').strip()
    if not name:
        return jsonify({'error': '模板名称不能为空'}), 400
    record = {'名称': name, '板块一': body.get('板块一', {}), '板块二': body.get('板块二', {})}
    data['templates'].append(record)
    write_json(TEMPLATES_FILE, data)
    log_history('template', name, 'create', _template_changes({}, record))
    return jsonify(record), 201

@app.route('/api/templates/<name>', methods=['PUT'])
def update_template(name):
    """原地更新模板（保持列表位置），支持通过 body.名称 改名"""
    data = read_json(TEMPLATES_FILE, {'templates': []})
    body = request.json or {}
    for i, t in enumerate(data['templates']):
        if t.get('名称') == name:
            new_name = (body.get('名称') or '').strip() or name
            new_record = {
                '名称': new_name,
                '板块一': body.get('板块一', t.get('板块一', {})),
                '板块二': body.get('板块二', t.get('板块二', {})),
            }
            data['templates'][i] = new_record  # 原位替换，顺序不变
            write_json(TEMPLATES_FILE, data)
            changes = _template_changes(t, new_record)
            if changes:
                log_history('template', name, 'update', changes)
            return jsonify(new_record)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/templates/reorder', methods=['POST'])
def reorder_templates():
    """按给定名称顺序重排模板（不改变内容，不记日志）"""
    body = request.json or {}
    order = body.get('order') or []
    data = read_json(TEMPLATES_FILE, {'templates': []})
    by_name = {t.get('名称'): t for t in data['templates']}
    new_list = [by_name[n] for n in order if n in by_name]
    for t in data['templates']:  # 未列入的保持原相对顺序附后
        if t.get('名称') not in order:
            new_list.append(t)
    data['templates'] = new_list
    write_json(TEMPLATES_FILE, data)
    return jsonify({'ok': True})

@app.route('/api/templates/<name>', methods=['DELETE'])
def delete_template(name):
    data = read_json(TEMPLATES_FILE, {'templates': []})
    before = len(data['templates'])
    data['templates'] = [t for t in data['templates'] if t.get('名称') != name]
    write_json(TEMPLATES_FILE, data)
    if len(data['templates']) != before:
        log_history('template', name, 'delete')
    return jsonify({'ok': True})

# ============================================================
# 改绑 / 改编号
# ============================================================
@app.route('/api/reassign-growth', methods=['POST'])
def reassign_growth_bases():
    body = request.json or {}
    growth_id = body.get('growth_id', '')
    base_ids = body.get('base_ids', [])
    if not growth_id:
        return jsonify({'error': 'growth_id required'}), 400
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    target_exists = any(g.get('生长编号') == growth_id for g in data['growths'])
    if not target_exists:
        return jsonify({'error': 'growth not found'}), 404
    old_map = {g.get('生长编号'): list(g.get('参与基底编号', []) or []) for g in data['growths']}
    for g in data['growths']:
        if g.get('生长编号') == growth_id:
            continue
        old = g.get('参与基底编号', []) or []
        g['参与基底编号'] = [b for b in old if b not in base_ids]
    for g in data['growths']:
        if g.get('生长编号') == growth_id:
            g['参与基底编号'] = base_ids
            break
    write_json(GROWTHS_FILE, data)
    # 记录本次改绑引起的所有生长参数变更（含被移除基底的其他生长）
    for g in data['growths']:
        old = old_map.get(g.get('生长编号'), []) or []
        new = g.get('参与基底编号', []) or []
        if old != new:
            log_history('growth', g.get('生长编号', ''), 'update', [{
                'field': '参与基底编号（改绑）',
                'from': '、'.join(old),
                'to': '、'.join(new),
            }])
    return jsonify({'ok': True})

@app.route('/api/rename-growth', methods=['POST'])
def rename_growth():
    body = request.json or {}
    old_id = (body.get('old_id') or '').strip()
    new_id = (body.get('new_id') or '').strip()
    if not old_id or not new_id:
        return jsonify({'error': 'old_id and new_id required'}), 400
    if not re.match(r'^G\d+$', new_id):
        return jsonify({'error': '编号格式必须为 G + 数字，如 G001'}), 400
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    old_exists = any(g.get('生长编号') == old_id for g in data['growths'])
    if not old_exists:
        return jsonify({'error': '原生长参数不存在'}), 404
    if new_id != old_id:
        conflict = any(g.get('生长编号') == new_id for g in data['growths'])
        if conflict:
            return jsonify({'error': f'编号 {new_id} 已存在'}), 409
    for g in data['growths']:
        if g.get('生长编号') == old_id:
            g['生长编号'] = new_id
            break
    write_json(GROWTHS_FILE, data)
    log_history('growth', old_id, 'update', [{'field': '生长编号', 'from': old_id, 'to': new_id}])
    return jsonify({'ok': True, 'new_id': new_id})

# ============================================================
# 生长 API
# ============================================================
@app.route('/api/growths', methods=['GET'])
def get_growths():
    return jsonify(read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []}))

@app.route('/api/growths', methods=['POST'])
def add_growth():
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    body = request.json or {}
    max_num = 0
    for g in data['growths']:
        gid = g.get('生长编号', '') or ''
        if gid.startswith('G') and gid[1:].isdigit():
            n = int(gid[1:])
            if n > max_num:
                max_num = n
    new_id = f"G{max_num + 1:03d}"
    record = {'生长编号': new_id, '参与基底编号': body.get('参与基底编号', []), '板块三': body.get('板块三', {})}
    data['growths'].append(record)
    write_json(GROWTHS_FILE, data)
    log_history('growth', new_id, 'create', _growth_changes({}, record))
    return jsonify(record), 201

@app.route('/api/growths/<growth_id>', methods=['GET'])
def get_growth(growth_id):
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    for g in data['growths']:
        if g.get('生长编号') == growth_id:
            return jsonify(g)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/growths/<growth_id>', methods=['PUT'])
def update_growth(growth_id):
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    body = request.json or {}
    for i, g in enumerate(data['growths']):
        if g.get('生长编号') == growth_id:
            old_record = dict(g)
            data['growths'][i] = {
                '生长编号': growth_id,
                '参与基底编号': body.get('参与基底编号', g.get('参与基底编号', [])),
                '板块三': body.get('板块三', g.get('板块三', {})),
            }
            write_json(GROWTHS_FILE, data)
            changes = _growth_changes(old_record, data['growths'][i])
            if changes:
                log_history('growth', growth_id, 'update', changes)
            return jsonify(data['growths'][i])
    return jsonify({'error': 'not found'}), 404

@app.route('/api/growths/<growth_id>', methods=['DELETE'])
def delete_growth(growth_id):
    data = read_json(GROWTHS_FILE, {'nextId': 1, 'growths': []})
    before = len(data['growths'])
    data['growths'] = [g for g in data['growths'] if g.get('生长编号') != growth_id]
    write_json(GROWTHS_FILE, data)
    if len(data['growths']) != before:
        log_history('growth', growth_id, 'delete')
    return jsonify({'ok': True})

# ============================================================
# 生长结果 API
# ============================================================
@app.route('/api/results', methods=['GET'])
def get_results():
    return jsonify(read_json(RESULTS_FILE, {'results': []}))

@app.route('/api/results/<base_id>', methods=['GET'])
def get_result(base_id):
    data = read_json(RESULTS_FILE, {'results': []})
    for r in data['results']:
        if r.get('基底编号') == base_id:
            return jsonify(r)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/results/<base_id>', methods=['POST', 'PUT'])
def upsert_result(base_id):
    data = read_json(RESULTS_FILE, {'results': []})
    body = request.json or {}
    record = {'基底编号': base_id, '板块四': body.get('板块四', {})}
    for i, r in enumerate(data['results']):
        if r.get('基底编号') == base_id:
            data['results'][i] = record
            write_json(RESULTS_FILE, data)
            return jsonify(record)
    data['results'].append(record)
    write_json(RESULTS_FILE, data)
    return jsonify(record), 201

@app.route('/api/results/<base_id>', methods=['DELETE'])
def delete_result(base_id):
    data = read_json(RESULTS_FILE, {'results': []})
    data['results'] = [r for r in data['results'] if r.get('基底编号') != base_id]
    write_json(RESULTS_FILE, data)
    return jsonify({'ok': True})

# ============================================================
# 图片注释 API
# ============================================================
@app.route('/api/image-annotations', methods=['GET'])
def get_image_annotations():
    return jsonify(read_json(IMAGE_ANNOT_FILE, {'annotations': {}}))

@app.route('/api/image-annotations', methods=['POST'])
def save_image_annotation():
    body = request.json or {}
    rel_path = body.get('rel_path', '')
    data = body.get('data', {})
    if not rel_path:
        return jsonify({'error': 'rel_path required'}), 400
    store = read_json(IMAGE_ANNOT_FILE, {'annotations': {}})
    if data:
        store['annotations'][rel_path] = data
    else:
        store['annotations'].pop(rel_path, None)
    write_json(IMAGE_ANNOT_FILE, store)
    return jsonify({'ok': True})

# ============================================================
# 自定义选项 API
# ============================================================
@app.route('/api/custom-options', methods=['GET'])
def get_custom_options():
    return jsonify(read_json(CUSTOM_OPTIONS_FILE, {}))

@app.route('/api/custom-options', methods=['POST'])
def add_custom_option():
    body = request.json or {}
    field = body.get('field', '').strip()
    option = body.get('option', '').strip()
    if not field or not option:
        return jsonify({'error': 'field and option required'}), 400
    store = read_json(CUSTOM_OPTIONS_FILE, {})
    arr = store.get(field, [])
    if option not in arr:
        arr.append(option)
    store[field] = arr
    write_json(CUSTOM_OPTIONS_FILE, store)
    return jsonify(store)

# ============================================================
# 事件记录 API
# ============================================================
@app.route('/api/events', methods=['GET'])
def get_events():
    return jsonify(read_json(EVENTS_FILE, {'nextId': 1, 'events': []}))

@app.route('/api/events', methods=['POST'])
def add_event():
    data = read_json(EVENTS_FILE, {'nextId': 1, 'events': []})
    body = request.json or {}
    new_id = f"E{data['nextId']:03d}"
    data['nextId'] += 1
    record = dict(body)
    record['事件编号'] = new_id
    temp_folder = body.get('_temp_folder')
    if temp_folder and temp_folder.startswith('temp_'):
        old_dir = os.path.join(EVENTS_ATTACH_DIR, temp_folder)
        new_dir = os.path.join(EVENTS_ATTACH_DIR, new_id)
        if os.path.isdir(old_dir):
            if os.path.isdir(new_dir):
                for f in os.listdir(old_dir):
                    src = os.path.join(old_dir, f)
                    if os.path.isfile(src):
                        dst = os.path.join(new_dir, f)
                        if not os.path.exists(dst):
                            shutil.move(src, dst)
                shutil.rmtree(old_dir, ignore_errors=True)
            else:
                shutil.move(old_dir, new_dir)
        for k, v in list(record.items()):
            if isinstance(v, list):
                record[k] = [
                    (p.replace(f"events/{temp_folder}/", f"events/{new_id}/") if isinstance(p, str) else p)
                    for p in v
                ]
            elif isinstance(v, str) and f"events/{temp_folder}/" in v:
                record[k] = v.replace(f"events/{temp_folder}/", f"events/{new_id}/")
        record.pop('_temp_folder', None)
    data['events'].append(record)
    write_json(EVENTS_FILE, data)
    return jsonify(record), 201

@app.route('/api/events/<event_id>', methods=['GET'])
def get_event(event_id):
    data = read_json(EVENTS_FILE, {'nextId': 1, 'events': []})
    for e in data['events']:
        if e.get('事件编号') == event_id:
            return jsonify(e)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/events/<event_id>', methods=['PUT'])
def update_event(event_id):
    data = read_json(EVENTS_FILE, {'nextId': 1, 'events': []})
    body = request.json or {}
    for i, e in enumerate(data['events']):
        if e.get('事件编号') == event_id:
            record = dict(body)
            record['事件编号'] = event_id
            temp_folder = body.get('_temp_folder')
            if temp_folder and temp_folder.startswith('temp_'):
                old_dir = os.path.join(EVENTS_ATTACH_DIR, temp_folder)
                new_dir = os.path.join(EVENTS_ATTACH_DIR, event_id)
                if os.path.isdir(old_dir):
                    os.makedirs(new_dir, exist_ok=True)
                    for f in os.listdir(old_dir):
                        src = os.path.join(old_dir, f)
                        if os.path.isfile(src):
                            dst = os.path.join(new_dir, f)
                            if not os.path.exists(dst):
                                shutil.move(src, dst)
                    shutil.rmtree(old_dir, ignore_errors=True)
                for k, v in list(record.items()):
                    if isinstance(v, list):
                        record[k] = [
                            (p.replace(f"events/{temp_folder}/", f"events/{event_id}/") if isinstance(p, str) else p)
                            for p in v
                        ]
                    elif isinstance(v, str) and f"events/{temp_folder}/" in v:
                        record[k] = v.replace(f"events/{temp_folder}/", f"events/{event_id}/")
            record.pop('_temp_folder', None)
            data['events'][i] = record
            write_json(EVENTS_FILE, data)
            return jsonify(record)
    return jsonify({'error': 'not found'}), 404

@app.route('/api/events/<event_id>', methods=['DELETE'])
def delete_event(event_id):
    data = read_json(EVENTS_FILE, {'nextId': 1, 'events': []})
    data['events'] = [e for e in data['events'] if e.get('事件编号') != event_id]
    write_json(EVENTS_FILE, data)
    d = os.path.join(EVENTS_ATTACH_DIR, event_id)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
    return jsonify({'ok': True})

@app.route('/api/events/upload/<event_id>/<field_key>', methods=['POST'])
def upload_event_image(event_id, field_key):
    if 'file' not in request.files:
        return jsonify({'error': 'no file'}), 400
    file = request.files['file']
    if not file.filename:
        return jsonify({'error': 'empty filename'}), 400
    base_dir = os.path.join(EVENTS_ATTACH_DIR, event_id)
    os.makedirs(base_dir, exist_ok=True)
    original = file.filename.replace('\\', '/').split('/')[-1]
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    ms = str(int(time.time() * 1000) % 1000).zfill(3)
    ext = os.path.splitext(original)[1].lower()
    stem = os.path.splitext(original)[0]
    filename = f"{ts}_{ms}_{stem}{ext}"
    save_path = os.path.join(base_dir, filename)
    if os.path.exists(save_path):
        filename = f"{ts}_{ms}_{int(time.time()*10000)%10000}_{stem}{ext}"
        save_path = os.path.join(base_dir, filename)
    file.save(save_path)
    rel = f"attachments/events/{event_id}/{filename}"
    return jsonify({'path': rel, 'filename': filename})

@app.route('/api/events/delete-img', methods=['POST'])
def delete_event_image():
    body = request.json or {}
    event_id = body.get('event_id', '')
    field_key = body.get('field_key', '')
    rel_path = body.get('rel_path', '')
    if not event_id or not field_key or not rel_path:
        return jsonify({'error': 'event_id/field_key/rel_path required'}), 400
    data = read_json(EVENTS_FILE, {'nextId': 1, 'events': []})
    for i, e in enumerate(data['events']):
        if e.get('事件编号') == event_id:
            arr = e.get(field_key) or []
            if not isinstance(arr, list):
                arr = [arr] if arr else []
            arr = [p for p in arr if p != rel_path]
            e[field_key] = arr
            data['events'][i] = e
            write_json(EVENTS_FILE, data)
            return jsonify({'ok': True})
    return jsonify({'error': 'event not found'}), 404

# ============================================================
# 附件扫描 / 上传 / 读取
# ============================================================
def _base_dir(base_id, type_name):
    return os.path.join(ATTACH_DIR, f"{base_id}-{type_name}")

def _history_dir(base_id, type_name):
    return os.path.join(_base_dir(base_id, type_name), '_history')

def _scan_one_base(base_id):
    result = {}
    all_images = []
    for type_name in ['Raman', 'SEM', 'AFM']:
        d = _base_dir(base_id, type_name)
        files_by_ext = {}
        if os.path.isdir(d):
            try:
                entries = sorted(os.listdir(d))
            except Exception:
                entries = []
            for name in entries:
                full = os.path.join(d, name)
                if not os.path.isfile(full):
                    continue
                ext = os.path.splitext(name)[1].lower()
                if ext in ('.tif', '.tiff'):
                    continue
                rel = f"attachments/{base_id}-{type_name}/{name}"
                files_by_ext.setdefault(ext, []).append({'filename': name, 'rel_path': rel})
                if ext in IMG_EXTS:
                    all_images.append({'type': type_name, 'filename': name, 'rel_path': rel})
        rules = TYPE_RULES[type_name]
        classified = {'data': [], 'process': [], 'image': [], 'others': []}
        for ext, items in files_by_ext.items():
            if ext in rules['data']:
                classified['data'].extend(items)
            elif ext in rules['process']:
                classified['process'].extend(items)
            elif ext in rules['image']:
                classified['image'].extend(items)
            else:
                classified['others'].extend(items)
        for k in classified:
            classified[k].sort(key=lambda x: x['filename'])
        result[type_name] = classified
    result['all_images'] = all_images
    return result

@app.route('/api/scan/<base_id>', methods=['GET'])
def scan_base(base_id):
    return jsonify(_scan_one_base(base_id))

@app.route('/api/scan-all', methods=['GET'])
def scan_all():
    bases_data = read_json(BASES_FILE, {'nextId': 1, 'bases': []})
    out = {}
    for b in bases_data['bases']:
        bid = b.get('编号')
        if bid:
            out[bid] = _scan_one_base(bid)
    return jsonify(out)

def _timestamp_str():
    return datetime.now().strftime('%Y-%m-%d %H-%M')

def _mtime_str(path):
    try:
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d %H-%M')
    except Exception:
        return _timestamp_str()

@app.route('/api/upload/<base_id>/<type_name>', methods=['POST'])
def upload_files(base_id, type_name):
    if type_name not in TYPE_RULES:
        return jsonify({'error': 'invalid type'}), 400
    if 'files' not in request.files:
        return jsonify({'error': 'no files'}), 400
    files = request.files.getlist('files')
    conflict_action = request.form.get('conflict_action', '')
    base_dir = _base_dir(base_id, type_name)
    history_dir = _history_dir(base_id, type_name)
    os.makedirs(base_dir, exist_ok=True)
    existing_names = set()
    if os.path.isdir(base_dir):
        for name in os.listdir(base_dir):
            if os.path.isfile(os.path.join(base_dir, name)):
                existing_names.add(name)
    to_save = []
    conflicts = []
    for f in files:
        original = f.filename or ''
        original = original.replace('\\', '/').split('/')[-1]
        if not original:
            continue
        final_name = f"{type_name}_{base_id}_{original}"
        if final_name in existing_names:
            conflicts.append({'original': original, 'final_name': final_name})
        to_save.append((f, original, final_name))
    if conflicts and not conflict_action:
        return jsonify({'conflict': True, 'conflicts': [c['final_name'] for c in conflicts]}), 409
    saved = []
    for f, original, final_name in to_save:
        if final_name in existing_names:
            if conflict_action == 'skip':
                # 同名文件直接跳过，不覆盖、不重复导入
                continue
            if conflict_action == 'overwrite':
                old_path = os.path.join(base_dir, final_name)
                os.makedirs(history_dir, exist_ok=True)
                mtime = _mtime_str(old_path)
                stem, ext = os.path.splitext(final_name)
                archived_name = f"{stem}_{mtime}{ext}"
                archive_path = os.path.join(history_dir, archived_name)
                if os.path.exists(archive_path):
                    archive_path = os.path.join(history_dir, f"{stem}_{mtime}_{_timestamp_str()}{ext}")
                try:
                    shutil.move(old_path, archive_path)
                except Exception:
                    pass
            elif conflict_action == 'timestamp':
                stem, ext = os.path.splitext(final_name)
                final_name = f"{stem}_{_timestamp_str()}{ext}"
        ext = os.path.splitext(final_name)[1].lower()
        if ext in ('.tif', '.tiff'):
            original_dir = os.path.join(base_dir, '_original')
            os.makedirs(original_dir, exist_ok=True)
            original_path = os.path.join(original_dir, final_name)
            try:
                f.save(original_path)
            except Exception as e:
                return jsonify({'error': f'保存原始 TIF 失败: {e}'}), 500
            png_name = os.path.splitext(final_name)[0] + '.png'
            png_path = os.path.join(base_dir, png_name)
            try:
                img = Image.open(original_path)
                if img.mode not in ('RGB', 'RGBA', 'L', 'P'):
                    img = img.convert('RGB')
                img.save(png_path, 'PNG')
                img.close()
            except Exception as e:
                return jsonify({'error': f'TIF 转 PNG 失败: {e}'}), 500
            rel = f"attachments/{base_id}-{type_name}/{png_name}"
            saved.append({'filename': png_name, 'rel_path': rel, 'original_tif': f"attachments/{base_id}-{type_name}/_original/{final_name}"})
        else:
            save_path = os.path.join(base_dir, final_name)
            try:
                f.save(save_path)
                rel = f"attachments/{base_id}-{type_name}/{final_name}"
                saved.append({'filename': final_name, 'rel_path': rel})
            except Exception as e:
                return jsonify({'error': f'保存失败: {e}'}), 500
    scan = _scan_one_base(base_id)
    return jsonify({'saved': saved, 'scan': scan})

@app.route('/api/attachment/<path:rel_path>', methods=['GET'])
def get_attachment(rel_path):
    full_path = os.path.join(DATA_DIR, rel_path)
    if not os.path.exists(full_path):
        return jsonify({'error': 'not found'}), 404
    directory = os.path.dirname(full_path)
    filename = os.path.basename(full_path)
    resp = send_from_directory(directory, filename)
    # 允许浏览器缓存附件，避免重复下载（前端用版本号控制缓存失效）
    resp.headers['Cache-Control'] = 'public, max-age=86400'
    return resp

# ============================================================
# 表格视图字段模板（columns 为字段 key 列表，preview 为自动生成的预览图 dataURL）
# ============================================================
@app.route('/api/table-templates', methods=['GET'])
def get_table_templates():
    return jsonify(read_json(TABLE_TEMPLATES_FILE, {'templates': []}))

@app.route('/api/table-templates', methods=['POST'])
def save_table_template():
    body = request.json or {}
    name = (body.get('name') or '').strip()
    columns = body.get('columns') or []
    if not name:
        return jsonify({'error': '模板名称不能为空'}), 400
    if not columns:
        return jsonify({'error': '字段不能为空'}), 400
    data = read_json(TABLE_TEMPLATES_FILE, {'templates': []})
    # 同名覆盖（前端已做确认）
    data['templates'] = [t for t in data['templates'] if t.get('name') != name]
    data['templates'].append({
        'name': name,
        'columns': columns,
        'preview': body.get('preview', ''),
        'created': datetime.now().isoformat(),
    })
    write_json(TABLE_TEMPLATES_FILE, data)
    return jsonify({'ok': True, 'templates': data['templates']})

@app.route('/api/table-templates/<path:name>', methods=['DELETE'])
def delete_table_template(name):
    data = read_json(TABLE_TEMPLATES_FILE, {'templates': []})
    data['templates'] = [t for t in data['templates'] if t.get('name') != name]
    write_json(TABLE_TEMPLATES_FILE, data)
    return jsonify({'ok': True})

@app.route('/api/open-folder', methods=['POST'])
def open_folder():
    body = request.json or {}
    rel_path = body.get('path', '')
    full_path = os.path.join(DATA_DIR, rel_path)
    target = full_path
    if not os.path.exists(target):
        parent = os.path.dirname(target)
        if os.path.exists(parent):
            target = parent
        else:
            return jsonify({'error': '路径不存在: ' + rel_path}), 404
    try:
        if platform.system() == 'Windows':
            target_win = os.path.normpath(target)
            if os.path.isfile(target_win):
                subprocess.Popen(['explorer', '/select,', target_win])
            else:
                subprocess.Popen(['explorer', target_win])
        elif platform.system() == 'Darwin':
            if os.path.isfile(target):
                subprocess.Popen(['open', '-R', target])
            else:
                subprocess.Popen(['open', target])
        else:
            subprocess.Popen(['xdg-open', os.path.dirname(target) if os.path.isfile(target) else target])
        return jsonify({'ok': True})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    print("=" * 50)
    print("  CVD 数据管理系统已启动")
    print("  请在浏览器访问： http://localhost:5000")
    print("  关闭此窗口即可退出程序")
    print("=" * 50)
    # 等 Flask 真正就绪后再自动打开浏览器（避免浏览器打开过早显示"拒绝连接"）
    import threading
    import webbrowser
    def _open_browser_when_ready():
        import socket
        import time
        for _ in range(60):
            try:
                s = socket.create_connection(('127.0.0.1', 5000), 1)
                s.close()
                webbrowser.open('http://127.0.0.1:5000/')
                return
            except OSError:
                time.sleep(1)
    threading.Thread(target=_open_browser_when_ready, daemon=True).start()
    app.run(host='127.0.0.1', port=5000, debug=False, threaded=True)