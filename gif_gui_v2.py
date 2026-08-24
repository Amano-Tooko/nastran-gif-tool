#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gif_gui.py —— Nastran 变形 GIF 生成器（PyQt5 图形界面版）

功能: 读取 Nastran .bdf + .h5，生成机构变形动画 GIF。
用法: python gif_gui.py    （或打包成 gif_gui.exe）
"""
import sys, os, re, math
import numpy as np

# ============================================================
#  核心逻辑（与 gif_tool 一致）
# ============================================================

def parse_lf16(s, start=8):
    return [s[j:j+16].strip() for j in range(start, len(s), 16)]

def f2f(t):
    t = t.strip()
    if not t: return None
    t = re.sub(r'([0-9.])-', r'\1e-', t)
    t = re.sub(r'([0-9.])\+', r'\1e+', t)
    return float(t)

def load_model(bdf_path):
    lines = open(bdf_path, encoding='utf-8', errors='replace').read().splitlines()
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
        if cp in ('', '0'): return (x, y, z)
        cid = int(cp)
        if cid not in frames: return (x, y, z)
        A, B, C = frames[cid]
        e3 = tuple(B[k]-A[k] for k in range(3)); L = math.sqrt(sum(a*a for a in e3)); e3 = tuple(a/L for a in e3)
        d = tuple(C[k]-A[k] for k in range(3)); proj = sum(d[k]*e3[k] for k in range(3))
        e1 = tuple(d[k]-proj*e3[k] for k in range(3)); L = math.sqrt(sum(a*a for a in e1)); e1 = tuple(a/L for a in e1)
        e2 = (e3[1]*e1[2]-e3[2]*e1[1], e3[2]*e1[0]-e3[0]*e1[2], e3[0]*e1[1]-e3[1]*e1[0])
        return (A[0]+x*e1[0]+y*e2[0]+z*e3[0], A[1]+x*e1[1]+y*e2[1]+z*e3[1], A[2]+x*e1[2]+y*e2[2]+z*e3[2])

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

    EDGE_DEF = {
        'CQUAD4': [(0,1),(1,2),(2,3),(3,0)], 'CTRIA3': [(0,1),(1,2),(2,0)],
        'CTETRA': [(0,1),(0,2),(0,3),(1,2),(1,3),(2,3)],
        'CHEXA': [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)],
        'CPENTA': [(0,1),(1,2),(2,0),(3,4),(4,5),(5,3),(0,3),(1,4),(2,5)],
    }
    edges = []; edge_prop = []; nid2idx = {}; idx = 0
    def get_idx(n):
        nonlocal idx
        if n not in nid2idx: nid2idx[n] = idx; idx += 1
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
                    edges.append((get_idx(nodes[a]), get_idx(nodes[b]))); edge_prop.append(prop)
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
        if dom >= 2: disp_by.setdefault(dom, {})[int(r['ID'])] = np.array([r['X'], r['Y'], r['Z']])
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

def generate_gif(bdf, h5, out, rot_axis, rot_angle, elev, azim, duration, highlight, region, log_cb, progress_cb=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Line3DCollection
    import PIL.Image

    base, nid2idx, edges, edge_prop = load_model(bdf)
    ncount = max(nid2idx.values()) + 1
    X0 = np.zeros((ncount, 3))
    for nid, i in nid2idx.items():
        X0[i] = base.get(nid, [0, 0, 0])
    time_domains, disp_by = load_results(h5)
    log_cb('节点 %d, 边 %d, 帧 %d' % (ncount, len(edges), len(time_domains)))

    hl = set(x.strip() for x in highlight.split(',') if x.strip())
    hl_mask = np.array([p in hl for p in edge_prop])

    if region:
        v = [float(x) for x in region.split(',')]
        lims = [(v[0],v[1]), (v[2],v[3]), (v[4],v[5])]
    else:
        allc = []
        for dom, t in time_domains:
            U = np.zeros((ncount, 3))
            for nid, u in disp_by.get(dom, {}).items():
                if nid in nid2idx: U[nid2idx[nid]] = u
            allc.append(rotate_pts(X0 + U, rot_axis, rot_angle))
        allc = np.concatenate(allc)
        lims = [(allc[:, k].min()-5, allc[:, k].max()+5) for k in range(3)]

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
        if hl_mask.any():
            ax.add_collection3d(Line3DCollection(segs[~hl_mask], colors='steelblue', linewidths=0.4, alpha=0.45))
            ax.add_collection3d(Line3DCollection(segs[hl_mask], colors='red', linewidths=1.0, alpha=0.9))
        else:
            ax.add_collection3d(Line3DCollection(segs, colors='steelblue', linewidths=0.4, alpha=0.5))
        ax.set_xlim(*lims[0]); ax.set_ylim(*lims[1]); ax.set_zlim(*lims[2])
        ax.set_box_aspect((1, 1, 1)); ax.view_init(elev=elev, azim=azim)
        ax.set_xlabel('X'); ax.set_ylabel('Y'); ax.set_zlabel('Z'); ax.set_title('t = %.0f s' % t)
        fig.canvas.draw()
        frames.append(np.asarray(fig.canvas.buffer_rgba())[:, :, :3].copy())
        log_cb('渲染帧 %d/%d (t=%.0fs)' % (di+1, len(time_domains), t))
        if progress_cb:
            progress_cb(di+1, len(time_domains))
    imgs = [PIL.Image.fromarray(fr) for fr in frames]
    imgs[0].save(out, save_all=True, append_images=imgs[1:], duration=duration, loop=0)
    log_cb('完成! GIF: ' + out)
    plt.close(fig)

# ============================================================
#  GUI
# ============================================================
from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QGroupBox, QLabel, QLineEdit, QPushButton, QComboBox, QSpinBox,
    QFileDialog, QMessageBox, QStatusBar, QProgressBar)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('gif_tool GUI —— Nastran 变形 GIF 生成器')
        self.resize(620, 420)
        self._build_ui()
        self.setStatusBar(QStatusBar())
        self.progress.setVisible(False)

    def _build_ui(self):
        cw = QWidget(); self.setCentralWidget(cw)
        root = QVBoxLayout(cw)

        # 文件输入控件
        self.le_bdf = QLineEdit(); self.bt_bdf = QPushButton('浏览...')
        self.le_h5 = QLineEdit(); self.bt_h5 = QPushButton('浏览...')
        self.le_out = QLineEdit(); self.bt_out = QPushButton('浏览...')

        g1 = QGroupBox('文件')
        v1 = QVBoxLayout()
        v1.addLayout(self._file_row('BDF 模型:', self.le_bdf, self.bt_bdf))
        v1.addLayout(self._file_row('H5 结果:', self.le_h5, self.bt_h5))
        v1.addLayout(self._file_row('输出 GIF:', self.le_out, self.bt_out))
        g1.setLayout(v1)
        root.addWidget(g1)

        # 选项
        g2 = QGroupBox('显示选项')
        grd = QGridLayout()
        grd.addWidget(QLabel('旋转轴:'), 0, 0)
        self.cb_axis = QComboBox(); self.cb_axis.addItems(['x', 'y', 'z', 'none'])
        grd.addWidget(self.cb_axis, 0, 1)
        grd.addWidget(QLabel('角度(°):'), 0, 2)
        self.sp_angle = QSpinBox(); self.sp_angle.setRange(-360, 360); self.sp_angle.setValue(90)
        grd.addWidget(self.sp_angle, 0, 3)

        grd.addWidget(QLabel('仰角:'), 1, 0)
        self.sp_elev = QSpinBox(); self.sp_elev.setRange(0, 90); self.sp_elev.setValue(20)
        grd.addWidget(self.sp_elev, 1, 1)
        grd.addWidget(QLabel('方位角:'), 1, 2)
        self.sp_azim = QSpinBox(); self.sp_azim.setRange(-180, 180); self.sp_azim.setValue(-60)
        grd.addWidget(self.sp_azim, 1, 3)

        grd.addWidget(QLabel('每帧(ms):'), 2, 0)
        self.sp_dur = QSpinBox(); self.sp_dur.setRange(50, 5000); self.sp_dur.setValue(600)
        grd.addWidget(self.sp_dur, 2, 1)

        grd.addWidget(QLabel('高亮属性(逗号分隔):'), 3, 0)
        self.le_hl = QLineEdit('25,17,24'); grd.addWidget(self.le_hl, 3, 1, 1, 3)

        grd.addWidget(QLabel('视图范围(可选):'), 4, 0)
        self.le_reg = QLineEdit(); self.le_reg.setPlaceholderText('xmin,xmax,ymin,ymax,zmin,zmax  留空=自动')
        grd.addWidget(self.le_reg, 4, 1, 1, 3)
        g2.setLayout(grd)
        root.addWidget(g2)

        # 按钮
        hb = QHBoxLayout()
        self.bt_go = QPushButton('生成 GIF'); self.bt_go.clicked.connect(self.on_generate)
        self.bt_open = QPushButton('打开结果'); self.bt_open.clicked.connect(self.on_open); self.bt_open.setEnabled(False)
        hb.addWidget(self.bt_go); hb.addWidget(self.bt_open); hb.addStretch()
        root.addLayout(hb)

        self.progress = QProgressBar(); self.progress.setRange(0, 0)
        root.addWidget(self.progress)

        self.lb_status = QLabel('就绪')
        root.addWidget(self.lb_status)

        self.bt_bdf.clicked.connect(lambda: self._pick(self.le_bdf, 'BDF 文件', '*.bdf'))
        self.bt_h5.clicked.connect(lambda: self._pick(self.le_h5, 'H5 结果文件', '*.h5'))
        self.bt_out.clicked.connect(lambda: self._save_pick(self.le_out, '输出 GIF', '*.gif'))

    def _file_row(self, label, le, bt):
        lay = QHBoxLayout(); lay.addWidget(QLabel(label)); lay.addWidget(le, 1); lay.addWidget(bt)
        return lay

    def _pick(self, le, title, ext):
        fn, _ = QFileDialog.getOpenFileName(self, title, '', ext)
        if fn: le.setText(fn)

    def _save_pick(self, le, title, ext):
        fn, _ = QFileDialog.getSaveFileName(self, title, '', ext)
        if fn: le.setText(fn)

    def _log(self, msg):
        self.lb_status.setText(msg)
        QApplication.processEvents()

    def on_generate(self):
        bdf = self.le_bdf.text().strip().strip('"')
        h5 = self.le_h5.text().strip().strip('"')
        out = self.le_out.text().strip().strip('"')
        if not bdf or not h5:
            QMessageBox.warning(self, '提示', '请选择 BDF 和 H5 文件')
            return
        if not out:
            out = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), 'deform.gif')
            self.le_out.setText(out)
        if not os.path.exists(bdf) or not os.path.exists(h5):
            QMessageBox.warning(self, '提示', '文件不存在')
            return
        self.progress.setVisible(True); self.bt_go.setEnabled(False)
        try:
            self._log('开始...')
            generate_gif(bdf, h5, out,
                rot_axis=self.cb_axis.currentText(), rot_angle=float(self.sp_angle.value()),
                elev=float(self.sp_elev.value()), azim=float(self.sp_azim.value()),
                duration=int(self.sp_dur.value()),
                highlight=self.le_hl.text().strip(), region=self.le_reg.text().strip(),
                log_cb=self._log)
            self.bt_open.setEnabled(True); self.last_out = out
            QMessageBox.information(self, '完成', 'GIF 已生成:\n' + out)
        except Exception as e:
            import traceback; traceback.print_exc()
            QMessageBox.critical(self, '出错', str(e))
        finally:
            self.progress.setVisible(False); self.bt_go.setEnabled(True)

    def on_open(self):
        out = getattr(self, 'last_out', '')
        if out and os.path.exists(out):
            os.startfile(out)
        else:
            QMessageBox.information(self, '提示', '还没有生成结果')

def main():
    app = QApplication(sys.argv)
    w = MainWindow(); w.show()
    sys.exit(app.exec_())

if __name__ == '__main__':
    main()
