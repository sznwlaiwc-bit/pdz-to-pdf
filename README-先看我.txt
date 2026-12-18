PDZ 自动截图转 PDF - Windows EXE 构建包
========================================

目标：生成可在 Windows 10/11 x64 上运行的单文件 EXE。最终使用者不需要安装 Python。

重要说明
--------
当前提供的是可在 GitHub 云端 Windows 构建的完整工程包，不是已经编译好的 EXE。
本次运行环境是 Linux，无法在此可靠地产生并测试 Windows EXE。请按下方步骤在 GitHub 云端构建；云端会使用 Windows 构建机，Python 只安装在云端，不需要装在你的电脑上。

云端构建步骤（只需浏览器）
------------------------
1. 登录 https://github.com/ ，创建一个新的空仓库，例如 pdz-to-pdf。
2. 解压本 ZIP，把其中全部文件和 .github 文件夹上传到仓库根目录。
   注意：.github 是隐藏目录，上传时要确保它也被上传，且路径为 .github/workflows/build-windows.yml。
3. 上传完成后，打开仓库顶部的 Actions 页面。
4. 左侧选择 “Build Windows EXE”。
5. 点击右侧 “Run workflow”，再点绿色的 “Run workflow”。
6. 等待构建完成，打开本次运行记录，在 Artifacts 区域下载
   “PDZ自动截图转PDF-Windows-x64”。
7. 解压下载的 artifact，即可得到“PDZ自动截图转PDF.exe”。

EXE 使用
--------
- Windows 10/11 x64；不需要安装 Python。
- 仍然需要电脑上安装可正常打开该书的超星阅读器。
- 打开 EXE，选择 PDZ，先在超星阅读器打开书籍并定位到起始页。
- 框选书页显示区域，建议先输入 2 或 3 页测试。
- 确认截图完整、无重页漏页后，再转换全书。

限制与注意
----------
1. 这是屏幕截图采集，不是 PDZ 解密或原始页面数据提取；输出清晰度受屏幕显示分辨率影响。
2. 采集时阅读器必须保持前台可见，不能被其他窗口遮挡；不要操作鼠标键盘。
3. 翻页键和翻页间隔因阅读器版本、动画速度而异，需要先小页数测试。
4. 仅处理自己有权保存的内容，并遵守阅读器许可和相关法律。
5. 当前 EXE 尚未在你的电脑上实测；Windows SmartScreen 可能对个人构建的未签名 EXE 发出提示。

文件说明
--------
PDZ自动截图转PDF.py       主程序源代码
requirements.txt          构建依赖清单
.github/workflows/...     GitHub 云端 Windows 自动构建流程
