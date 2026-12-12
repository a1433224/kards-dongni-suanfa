# 发布到 GitHub（v1.0.0）

本仓库已经初始化并提交好了，剩下三步：建远程仓库 → 推上去 → 挂 Release 附件。

## 1. 建仓库

打开 <https://github.com/new>，仓库名建议 **`kards-dongni-suanfa`**（英文名 URL 好看；中文名会被编码成 `%E4%B8%9C…`），
**不要**勾「Add a README / .gitignore / license」（本地已有）。

## 2. 推上去（两种方式，任选）

**方式一：双击 `推送.bat`**（在项目根目录），按提示输入一次 GitHub 用户名，
会自动配好 remote、推 main 和 tag，并在最后打开 Release 上传页。

**方式二：手动敲命令**

在 `F:\kards\kards——东尼算法` 里执行（把 `你的用户名` 换成你的）：

```bat
git remote add origin https://github.com/你的用户名/kards-dongni-suanfa.git
git branch -M main
git push -u origin main
git push --tags
```

第一次 push 会弹浏览器让你登录 GitHub，点授权即可。

## 3. 挂 Release 附件

仓库页右侧 **Releases → Draft a new release**：

- **Choose a tag**：`v1.0.0`（已存在，直接选）
- **Release title**：`kards——东尼算法 v1.0.0`
- **描述**：把 `docs/RELEASE_v1.0.0.md` 的内容整段粘进去
- **Attach binaries**（三个 exe + 集成包，仓库里没有，必须手传）：
  - `F:\kards\dist\kards——东尼算法_v1.0.0.zip`（91 MB，整合包，**推荐只传这个**）
  - 或者分别传 `F:\kards\kards——东尼算法\东尼算法.exe`、`卡图采集.exe`、`安装环境.exe`
- 点 **Publish release**

> 单个附件上限 2 GB，91 MB 的 zip 没问题。exe 没进仓库（`.gitignore` 里排除了），只能走 Release 附件。

## 之后更新版本

```bat
git add -A
git commit -m "说明这次改了什么"
git push
git tag v1.1.0
git push --tags
```
然后照第 3 步再发一个 Release。