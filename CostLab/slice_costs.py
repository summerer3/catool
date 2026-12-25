"""Offline, cost-only PrusaSlicer pass. No machine instructions are exported."""
import argparse
import base64
import csv
import hashlib
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

from costs import part_path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HEADERS = ['编号', '零件', '数量', '材质', '原色', '壁圈', '顶底层', '填充%', '支撑',
           '帽檐mm', '常规g', '常规秒', '试省g', '试省秒', '源文件SHA256']
HTML = '''<!doctype html><script>
let loaded=false, logs=[], warnings=[];
var Module={noInitialRun:true, print:x=>logs.push(x), printErr:x=>warnings.push(x),
            onRuntimeInitialized:()=>{loaded=true;}};
</script><script src="/prusa-slicer.js"></script>'''
SLICE = r'''([data,args])=>{
    const fs=Module.FS;
    fs.writeFile('job.stl',Uint8Array.from(atob(data),c=>c.charCodeAt(0)));
    const code=Module.callMain(args);
    if (code || !fs.analyzePath('job.gcode').exists)
        throw Error([code,...logs.slice(-8),...warnings].join('\n'));
    const text=fs.readFile('job.gcode',{encoding:'utf8'});
    return {head:text.slice(0,110),stats:text.slice(-26000).split('\n').filter(row=>
      /^; (total filament used \[g\]|estimated printing time \(normal mode\)|fill_density|filament_density|filament_type|perimeters|support_material|top_solid_layers|bottom_solid_layers|support_material_spacing|infill_speed|travel_speed|external_perimeter_speed|brim_width) = /.test(row)),
      warnings:warnings.filter(w=>!w.includes('Blocking on the main thread'))};
}'''


def pieces():
    for path in sorted((ROOT/'PawLab').glob('0*/打印清单.csv')):
        with path.open(encoding='utf-8-sig') as f:
            for row in csv.DictReader(f):
                file = path.parent/'STL'/row['STL']
                key = file.stem[:2]
                structural = key in ('D1', 'D5', 'D6', 'E1', 'E4', 'E5')
                moving = key in ('A3', 'B5', 'B6', 'B7', 'I5', 'I8', 'C4', 'D4', 'E7', 'F3', 'F5') or file.stem == 'B3_drum'
                note = row['方向与支撑']
                support = '支撑' in note and key not in ('F5', 'B5', 'I8', 'E7')
                brim = 8 if '帽檐' in note or key == 'I1' else 0
                yield (int(path.parent.name[:2]), file, int(row['件数']), 'PETG', row['原色 HEX'],
                       6 if structural else 4, 5, 40 if structural else 60 if moving else 25, support, brim)
    for name, color, fill, support in [('01_Bowl', '奶油白', 15, True), ('02_Lantern', '奶油白', 10, False),
                                       ('03_Parasol', '鼠尾草绿', 7, False)]:
        yield (8, ROOT/'budaowong/Mochi/STL'/(name+'.stl'), 1, 'PLA', color, 3, 4,
               fill, support, 8 if support else 0)
    for name, wall, fill in [('base', 3, 15), ('lid', 3, 15), ('dome', 2, 10), ('turret', 3, 30),
                             ('crank', 4, 100), ('slider', 3, 30), ('led_tray', 3, 15)]:
        yield (10, part_path(10, name+'.stl'), 1, 'PLA', '透明' if name == 'dome' else '白色',
               wall, 4, fill, False, 6 if name == 'base' else 0)


def measure(ctx, item, lean):
    _, file, _, material, _, walls, layers, density, support, brim = item
    params = ['--export-gcode', '--output', 'job.gcode', '--bed-shape', '0x0,260x0,260x260,0x260',
              '--center', '130,130', '--nozzle-diameter', '0.4', '--filament-diameter', '1.75',
              '--filament-type', material, '--filament-density', '1.27' if material == 'PETG' else '1.24',
              '--layer-height', '0.2', '--first-layer-height', '0.2', '--skirts', '0',
              '--perimeters', str(walls), '--top-solid-layers', str(layers), '--bottom-solid-layers', str(layers),
              '--fill-density', f'{density}%', '--fill-pattern', 'gyroid' if file.stem == 'dome' else 'rectilinear',
              '--brim-width', str(brim), '--external-perimeter-speed', '30', '--perimeter-speed', '50',
              '--top-solid-infill-speed', '30', '--infill-speed', '80' if lean else '60',
              '--travel-speed', '160' if lean else '120', '--filament-max-volumetric-speed', '8']
    if support:
        params += ['--support-material', '--support-material-style', 'snug',
                   '--support-material-threshold', '45', '--support-material-interface-layers', '3',
                   '--support-material-spacing', '3.5' if lean else '2.5']
        if file.stem == '01_Bowl':
            params += ['--support-material-buildplate-only']
    page = ctx.new_page()
    try:
        ctx.new_cdp_session(page).send('Emulation.setHardwareConcurrencyOverride', {'hardwareConcurrency': 3})
        page.goto('https://bench.invalid/')
        page.wait_for_function('loaded', timeout=15000)
        result = page.evaluate(SLICE, [base64.b64encode(file.read_bytes()).decode(), params+['job.stl']])
    finally:
        page.close()
    if 'PrusaSlicer 2.9.0' not in result['head'] or result['warnings']:
        raise ValueError((file, result))
    stats = dict(line[2:].split(' = ', 1) for line in result['stats'])
    for k, v in {'fill_density': f'{density}%', 'perimeters': str(walls), 'top_solid_layers': str(layers),
                 'bottom_solid_layers': str(layers), 'filament_type': material, 'support_material': str(int(support)),
                 'infill_speed': '80' if lean else '60', 'travel_speed': '160' if lean else '120',
                 'external_perimeter_speed': '30', 'brim_width': str(brim)}.items():
        if stats.get(k) != v:
            raise ValueError((file, k, v, stats))
    grams = float(stats['total filament used [g]'])
    seconds = sum(int(num)*{'d':86400, 'h':3600, 'm':60, 's':1}[unit] for num, unit in
                  re.findall(r'(\d+)([dhms])', stats['estimated printing time (normal mode)']))
    if grams <= 0 or seconds <= 0:
        raise ValueError((file, stats))
    return grams, seconds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('engine', type=Path, help='prusa-slicer@0.0.2/dist/prusa-slicer.js')
    parser.add_argument('--chrome', default='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
    parser.add_argument('--output', type=Path, default=HERE/'切片对照.csv')
    args = parser.parse_args()
    headers = {'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Opener-Policy': 'same-origin'}

    def local_only(route):
        if route.request.url == 'https://bench.invalid/':
            route.fulfill(status=200, body=HTML, content_type='text/html', headers=headers)
        elif route.request.url == 'https://bench.invalid/prusa-slicer.js':
            route.fulfill(status=200, path=str(args.engine.resolve()), content_type='application/javascript',
                          headers=headers)
        else:
            route.abort()

    with sync_playwright() as api:
        browser = api.chromium.launch(executable_path=args.chrome, headless=True)
        ctx = browser.new_context(service_workers='block')
        ctx.route('**/*', local_only)
        rows = []
        for item in pieces():
            n, file, *values = item
            base, lean = measure(ctx, item, False), measure(ctx, item, True)
            print(n, file.name, base, lean, flush=True)
            rows.append([n, file.name, *values, *base, *lean, hashlib.sha256(file.read_bytes()).hexdigest()])
        browser.close()
    with args.output.open('w', encoding='utf-8-sig', newline='') as f:
        csv.writer(f).writerows([HEADERS, *rows])


if __name__ == '__main__':
    main()
