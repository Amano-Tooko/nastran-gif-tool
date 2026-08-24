# nastran-gif-tool

![demo](demo/029_demo.gif)

A small tool to turn **MSC Nastran BDF + HDF5 results** into a deformed mechanism animation GIF.

一个把 **MSC Nastran BDF + HDF5 结果** 转换成机构变形动画 GIF 的小工具。

---

## 功能 / Features

- Read Nastran `.bdf` model and `.h5` result file.
- Generate a 3D wireframe deformation animation as `.gif`.
- GUI version for Windows.
- Command-line version for automation.
- Supports:
  - Small-field fixed format (e.g. `CQUAD4   10000  1 ...`)
  - Large-field format (e.g. `CQUAD4* ...` + `*` continuation lines)
  - Free-field comma-separated format (e.g. `CQUAD4,10000,1,...`)
- Highlight selected property IDs in red.

支持读取 Nastran BDF 模型和 HDF5 结果文件，并生成 3D 线框变形动画 GIF。
同时提供 Windows 图形界面版和命令行版。
支持小字段、大字段、自由字段逗号分隔三种 BDF 格式。

---

## 截图 / Demo

![demo](demo/029_demo.gif)

The demo above is generated from `029.bdf` + `029.h5`.

---

## 使用 / Usage

### Windows GUI

Download the latest `gif_gui_v2.exe` or `gif_gui_win7.exe` from [Releases](../../releases), then double-click to run.

1. Select BDF file.
2. Select H5 result file.
3. Set output GIF path.
4. Click “生成 GIF”.

### Command-line

```bash
python gif_tool.py --bdf model.bdf --h5 result.h5 --out deform.gif --rotate none
```

More options:

```bash
--rotate none|x90|x-90     rotation preset
--elev 20                  3D view elevation
--azim -60                 3D view azimuth
--duration 600             frame duration (ms)
--highlight 25,17,24       highlight property IDs in red
--region xmin,xmax,ymin,ymax,zmin,zmax
```

---

## 运行环境 / Requirements

- Python 3.8+
- Windows (for the packaged GUI exe)
- Dependencies:
  - numpy
  - h5py
  - matplotlib
  - Pillow
  - PyQt5 (GUI only)

```bash
pip install -r requirements.txt
```

---

## 从源码打包 / Build EXE

```bash
pip install pyinstaller
pyinstaller gif_gui_v2.spec
pyinstaller gif_gui_win7.spec
```

Output will be in `dist/`.

---

## 已知限制 / Known Limitations

- Only supports displacement animation; stress/strain is not displayed.
- Currently supports these element types:
  - CQUAD4
  - CTRIA3
  - CTETRA
  - CHEXA
  - CPENTA
- The HDF5 file must be MSC Nastran output with:
  - `NASTRAN/RESULT/NODAL/DISPLACEMENT`
  - `NASTRAN/RESULT/DOMAINS`

---

## 常见问题 / FAQ

**Q: Why did I get `max() iterable argument is empty`?**

A: Older versions could not parse all BDF formats. The current version supports small-field, large-field and free-field comma-separated BDF files. If you still see this error, please confirm the BDF contains supported element cards such as `CQUAD4` / `CTRIA3`.

---

## License

MIT
