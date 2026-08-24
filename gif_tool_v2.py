#!/usr/bin/env python3
"""
gif_tool.py  —  Nastran BDF + HDF5 result → 机构变形 GIF 动画工具

用法:
    python gif_tool.py --bdf model.bdf --h5 results.h5 --out out.gif
    python gif_tool.py --bdf model.bdf --h5 results.h5 --out out.gif --rotate x-90 --highlight 25,17,24

参数:
    --bdf        Nastran 输入文件 (.bdf)
    --h5         Nastran HDF5 结果文件 (.h5)
    --out        输出 GIF 路径 (默认 model_deform.gif)
    --rotate     绕 X 轴旋转: none | x90 | x-90   (默认 x-90)
    --elev       3D 视角仰角   (默认 20)
    --azim       3D 视角方位角 (默认 -60)
    --duration   每帧毫秒      (默认 600)
    --highlight  要高亮的属性号(prop), 逗号分隔, 如 "25,17,24"
    --region     视图范围 "xmin,xmax,ymin,ymax,zmin,zmax" (可选, 默认自动)
"""
import re, math, sys, os, argparse
import numpy as np

def parse_lf16(s, start=8):
    return [s[j:j+16].strip() for j in range(start, len(s), 16)]

def f2f(t):
    t = t.strip()
    if not t: return None
    t = re.sub(r'([0-9.])-', r'\1e-', t)
    t = re.sub(r'([0-9.])\+', r'\1e+', t)
    return float(t)

def load_model(bdf_path):
    """返回 base(节点ID->全局坐标), edges(带prop标记), nid2idx, idx"""
    lines = open(bdf_path, encoding='utf-8', errors='replace').read().splitlines()

    # ---- coordinate frames (CORD2R) ----
    frames = {}
    i = 0
    while i < len(lines):
        s = lines[i]
        if s.startswith('CORD2R*'):
            f1 = parse_lf16(s); cid = int(f1[0])
            a1, a2 = f1[2], f1[3]
            f2 = parse_lf16(lines[i+1]); a3, b1, b2, b3 = f2[0], f2[1], f2[2], f2[3]
            f3 = parse_lf16(lines[i+2]); c1, c2, c3 = f3[0], f3[1], f3[2]
            frames[cid] = ([f2f(a1),f2f(a2),f2f(a3)], [f2f(b1),f2f(b2),f2f(b3)], [f2f(c1),f2f(c2),f2f(c3)])
            i += 3; continue
        if s.startswith('CORD2R '):
            p = s.split(); cid = int(p[1])
            A = [f2f(p[2]),f2f(p[3]),f2f(p[4])]; B = [f2f(p[5]),f2f(p[6]),f2f(p[7])]
            nxt = lines[i+1]
            if nxt.startswith('*'):
                ff = parse_lf16(nxt); C = [f2f(ff[0]),f2f(ff[1]),f2f(ff[2])]
            else:
                cp = nxt.split(); C = [f2f(cp[0]) if len(cp)>0 else 0, f2f(cp[1]) if len(cp)>1 else 0, f2f(cp[2]) if len(cp)>2 else 0]
            frames[cid] = [A, B, C]; i += 2; continue
        i += 1

    def to_global(cp, x, y, z):
        if cp in ('', '0'):
            return (x, y, z)
        cid = int(cp)
        if cid not in frames:
            return (x, y, z)
        A, B, C = frames[cid]
        e3 = tuple(B[k]-A[k] for k in range(3)); L = math.sqrt(sum(a*a for a in e3)); e3 = tuple(a/L for a in e3)
        d = tuple(C[k]-A[k] for k in range(3)); proj = sum(d[k]*e3[k] for k in range(3))
        e1 = tuple(d[k]-proj*e3[k] for k in range(3)); L = math.sqrt(sum(a*a for a in e1)); e1 = tuple(a/L for a in e1)
        e2 = (e3[1]*e1[2]-e3[2]*e1[1], e3[2]*e1[0]-e3[0]*e1[2], e3[0]*e1[1]-e3[1]*e1[0])
        return (A[0]+x*e1[0]+y*e2[0]+z*e3[0], A[1]+x*e1[1]+y*e2[1]+z*e3[1], A[2]+x*e1[2]+y*e2[2]+z*e3[2])

    # ---- base coordinates (with CP transforms → assembly/basic system) ----
    base = {}
    i = 0
    while i < len(lines):
        s = lines[i]
        if s.startswith('GRID*'):
            f1 = parse_lf16(s)
            try: gid = int(f1[0])
            except: i += 2; continue
            cp = f1[1] if len(f1) > 1 else ''
            x = f1[2] if len(f1) > 2 else ''; y = f1[3] if len(f1) > 3 else ''
            f2 = parse_lf16(lines[i+1]) if lines[i+1].startswith('*') else []
            z = f2[0] if len(f2) > 0 else ''
            try: base[gid] = np.array(to_global(cp, f2f(x), f2f(y), f2f(z)))
            except: pass
            i += 2; continue
        if s.startswith('GRID,'):
            p = [x.strip() for x in s.split(',')]
            if len(p) >= 2 and p[1].isdigit():
                cp = p[2] if len(p) > 2 else ''
                x = p[3] if len(p) > 3 else '0'
                y = p[4] if len(p) > 4 else '0'
                z = p[5] if len(p) > 5 else '0'
                try: base[int(p[1])] = np.array(to_global(cp, f2f(x), f2f(y), f2f(z)))
                except: pass
        if s.startswith('GRID '):
            p = s.split()
            if len(p) >= 6 and p[1].isdigit():
                cp = p[2] if len(p) > 2 else ''
                try: base[int(p[1])] = np.array(to_global(cp, f2f(p[3]), f2f(p[4]), f2f(p[5]) if len(p) > 5 else 0))
                except: pass
        i += 1

    # ---- elements → edges (each edge tagged with its element prop) ----
    EDGE_DEF = {
        'CQUAD4': [(0,1),(1,2),(2,3),(3,0)], 'CTRIA3': [(0,1),(1,2),(2,0)],
        'CTETRA': [(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)],
        'CHEXA': [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)],
        'CPENTA': [(0,1),(1,2),(2,0),(3,4),(4,5),(5,3),(0,3),(1,4),(2,5)],
    }
    edges = []       # (i1, i2)
    edge_prop = []   # prop of each edge
    nid2idx = {}; idx = 0
    def get_idx(n):
        nonlocal idx
        if n not in nid2idx:
            nid2idx[n] = idx; idx += 1
        return nid2idx[n]
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s or s.startswith('$'):
            i += 1; continue
        m = re.match(r'([A-Z][A-Z0-9]*)', s)
        if not m:
            i += 1; continue
        name = m.group(1)
        if name in EDGE_DEF:
            # 大字段格式：CQUAD4* / CTRIA3* 等，字段宽 16，并使用 * 续行
            if len(s) > len(name) and s[len(name)] == '*':
                fields = parse_lf16(ln)
                i += 1
                while i < len(lines) and lines[i].strip().startswith('*'):
                    fields += parse_lf16(lines[i])
                    i += 1
                if not (fields and fields[0].strip().isdigit()):
                    continue
                prop = fields[1].strip() if len(fields) > 1 else ''
                nodes = [int(x.strip()) for x in fields[2:] if x.strip().isdigit()]
            elif ',' in ln:
                parts = [x.strip() for x in ln.split(',')]
                if len(parts) < 3 or not parts[1].isdigit():
                    i += 1; continue
                prop = parts[2] if len(parts) > 2 else ''
                nodes = [int(x) for x in parts[3:] if x.isdigit()]
            else:
                fld = [ln[j:j+8].strip() for j in range(8,72,8)]
                if not (fld and fld[0].isdigit()):
                    i += 1; continue
                prop = fld[1]
                nodes = [int(x) for x in fld[2:] if x.isdigit()]



            for a, b in EDGE_DEF[name]:
                if a < len(nodes) and b < len(nodes):
                    edges.append((get_idx(nodes[a]), get_idx(nodes[b])))
                    edge_prop.append(prop)
            if len(s) > len(name) and s[len(name)] == '*':
                continue



        i += 1
    if not nid2idx:
        raise ValueError('BDF 中没有解析到任何单元节点：请检查 BDF 是否包含 CQUAD4/CTRIA3/CTETRA/CHEXA/CPENTA 单元，且格式受支持')
    return base, nid2idx, np.array(edges, dtype=np.int64), np.array(edge_prop)

def load_results(h5_path):
    import h5py
    f = h5py.File(h5_path, 'r')
    disp = f['NASTRAN/RESULT/NODAL/DISPLACEMENT'][:]
    domains = f['NASTRAN/RESULT/DOMAINS'][:]
    time_domains = sorted([(int(r['ID']), float(r['TIME_FREQ_EIGR'])) for r in domains if int(r['ID']) >= 2], key=lambda x: x[1])
    disp_by = {}
    for r in disp:
        dom = int(r['DOMAIN_ID'])
        if dom >= 2:
            disp_by.setdefault(dom, {})[int(r['ID'])] = np.array([r['X'], r['Y'], r['Z']])
    f.close()
    return time_domains, disp_by

def rotate_pts(P, axis, angle_deg):
    """绕 axis(x/y/z) 旋转 angle_deg 度（右手定则）。axis 为空/'none' 时不转。"""
    if not axis or axis == 'none':
        return P.copy()
    th = math.radians(float(angle_deg))
    c, s = math.cos(th), math.sin(th)
    Q = P.copy()
    if axis == 'x':
        Q[:,1], Q[:,2] = c*P[:,1] - s*P[:,2], s*P[:,1] + c*P[:,2]
    elif axis == 'y':
        Q[:,0], Q[:,2] = c*P[:,0] + s*P[:,2], -s*P[:,0] + c*P[:,2]
    elif axis == 'z':
        Q[:,0], Q[:,1] = c*P[:,0] - s*P[:,1], s*P[:,0] + c*P[:,1]
    return Q

def app_dir():
    """返回程序所在目录（exe 或脚本所在文件夹）"""
    if getattr(sys, 'frozen', False):   # PyInstaller 打包的 exe
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))

def main():
    ap = argparse.ArgumentParser(description='Nastran BDF+H5 → 机构变形 GIF')
    ap.add_argument('--bdf', default='')
    ap.add_argument('--h5', default='')
    ap.add_argument('--out', default='')
    ap.add_argument('--rotate', default='', choices=['none', 'x90', 'x-90'], help='旧参数: 预设旋转')
    ap.add_argument('--rot-axis', default='x', choices=['x', 'y', 'z', 'none'], help='旋转轴 (配合 --rot-angle)')
    ap.add_argument('--rot-angle', type=float, default=90.0, help='旋转角度(度)')
    ap.add_argument('--elev', type=float, default=20)
    ap.add_argument('--azim', type=float, default=-60)
    ap.add_argument('--duration', type=int, default=600)
    ap.add_argument('--highlight', default='', help='comma-separated props to highlight in red')
    ap.add_argument('--region', default='', help='xmin,xmax,ymin,ymax,zmin,zmax')
    args = ap.parse_args()

    # ---- 旋转参数解析：兼容旧 --rotate ----
    rot_axis, rot_angle = args.rot_axis, args.rot_angle
    if args.rotate:
        if args.rotate == 'x-90': rot_axis, rot_angle = 'x', 90.0
        elif args.rotate == 'x90':  rot_axis, rot_angle = 'x', -90.0
        else: rot_axis, rot_angle = 'none', 0.0

    # ---- 交互模式：缺参数时提示输入 ----
    if not args.bdf or not args.h5:
        print('='*60)
        print('  gif_tool —— Nastran 结果变形 GIF 工具')
        print('='*60)
    if not args.bdf:
        args.bdf = input('BDF 模型文件路径: ').strip().strip('"')
    if not args.h5:
        args.h5 = input('H5 结果文件路径: ').strip().strip('"')
    if not args.out:
        default_out = os.path.join(app_dir(), 'deform.gif')
        args.out = input('输出 GIF 路径 (回车默认 %s): ' % default_out).strip().strip('"') or default_out
    if not os.path.exists(args.bdf):
        print('错误: BDF 文件不存在: ' + args.bdf)
        input('按回车退出...')
        sys.exit(1)
    if not os.path.exists(args.h5):
        print('错误: H5 文件不存在: ' + args.h5)
        input('按回车退出...')
        sys.exit(1)

    base, nid2idx, edges, edge_prop = load_model(args.bdf)
    ncount = max(nid2idx.values()) + 1
    X0 = np.zeros((ncount, 3))
    for nid, i in nid2idx.items():
        X0[i] = base.get(nid, [0, 0, 0])

    time_domains, disp_by = load_results(args.h5)
    print('nodes:', ncount, 'edges:', len(edges), 'frames:', len(time_domains))

    # highlight prop set
    hl = set(x.strip() for x in args.highlight.split(',') if x.strip())
    hl_mask = np.array([p in hl for p in edge_prop])

    # view limits
    if args.region:
        v = [float(x) for x in args.region.split(',')]
        lims = [(v[0], v[1]), (v[2], v[3]), (v[4], v[5])]
    else:
        allc = []
        for dom, t in time_domains:
            U = np.zeros((ncount, 3))
            for nid, u in disp_by.get(dom, {}).items():
                if nid in nid2idx: U[nid2idx[nid]] = u
            allc.append(rotate_pts(X0 + U, rot_axis, rot_angle))
        allc = np.concatenate(allc)
        lims = [(allc[:, k].min() - 5, allc[:, k].max() + 5) for k in range(3)]
    print('view limits:', [ (round(a), round(b)) for a, b in lims ])

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    import PIL.Image

    fig = plt.figure(figsize=(8, 6.5), dpi=110)
    ax = fig.add_subplot(111, projection='3d')
    frames = []
    for di, (dom, t) in enumerate(time_domains):
        U = np.zeros((ncount, 3))
        for nid, u in disp_by.get(dom, {}).items():
            if nid in nid2idx: U[nid2idx[nid]] = u
        Xd = rotate_pts(X0 + U, rot_axis, rot_angle)
        segs = np.stack([Xd[edges[:, 0]], Xd[edges[:, 1]]], axis=1)
        ax.clear()
        # normal edges
        if hl_mask.any():
            lc = Line3DCollection(segs[~hl_mask], colors='steelblue', linewidths=0.4, alpha=0.45)
            ax.add_collection3d(lc)
            lch = Line3DCollection(segs[hl_mask], colors='red', linewidths=1.0, alpha=0.9)
            ax.add_collection3d(lch)
        else:
            lc = Line3DCollection(segs, colors='steelblue', linewidths=0.4, alpha=0.5)
            ax.add_collection3d(lc)
        ax.set_xlim(*lims[0]); ax.set_ylim(*lims[1]); ax.set_zlim(*lims[2])
        ax.set_box_aspect((1, 1, 1))
        ax.view_init(elev=args.elev, azim=args.azim)
        ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z')
        ax.set_title('t = %.0f s' % t)
        fig.canvas.draw()
        frames.append(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy())
        print('frame %d t=%.0f' % (di, t))

    imgs = [PIL.Image.fromarray(fr) for fr in frames]
    imgs[0].save(args.out, save_all=True, append_images=imgs[1:], duration=args.duration, loop=0)
    print('完成! GIF 已保存: ' + args.out)
    try:
        input('按回车键退出...')
    except EOFError:
        pass

if __name__ == '__main__':
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('\n程序出错: %s' % e)
        try:
            input('按回车键退出...')
        except EOFError:
            pass
        sys.exit(1)
