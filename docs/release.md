# 发布与凭据管理

这份文档只写流程和规则，**不写任何凭据**。仓库里、提交历史里、Issue 里都不该出现令牌。

## 一、三条原则

1. **账号密码不用于自动化**。密码只用于网页登录；命令行推送用令牌或部署公钥。
2. **一次性凭据**：发布前临时输入，用一次立刻撤销，下次发布重新输入。有效期设 7 天只是兜底。
3. **不放仓库**：令牌不进代码、不进 remote URL、不进 `.git/config`、不进 Issue/PR/聊天记录。

## 二、两端用什么凭据

| 平台 | 推荐凭据 | 权限范围 | 有效期 | 撤销入口 |
|---|---|---|---|---|
| Gitee | 私人令牌 | `projects`（仓库读写） | 7 天 | 设置 → 私人令牌 → 删除 |
| Gitee（备选） | 部署公钥 | 单仓库、可写 | 长期 | 仓库 → 管理 → 部署公钥 |
| GitHub | Fine-grained PAT | Only select repositories → 本仓库；Contents: Read and write | 7 天 | Settings → Developer settings → Tokens |
| GitHub（备选） | Deploy key（Allow write access） | 单仓库、可写 | 长期 | 仓库 → Settings → Deploy keys |

不要用 classic PAT（`repo` 全仓库权限），也不要往 remote URL 里写账密：

```bash
# 不要这样
git remote set-url origin https://user:token@gitee.com/owner/repo.git
```

remote 里一旦写进去，`.git/config` 就长期存着明文凭据。

## 三、发布流程

```bash
# 1. 自检（含敏感数据扫描：工作区 + 历史）
python -m unittest discover -s tests -v
python tests/smoke_gui.py
python tools/check_secrets.py --history

# 2. 更新 CHANGELOG（版本号 + 日期 + 变更小节），确认 README 里的版本号一致

# 3. 打标签（附注标签，写一句话摘要）
git tag -a v1.0.4-beta -m "v1.0.4-beta：一句话摘要"

# 4. 推代码与标签（凭据用一次性方式，见第四节）
git push origin main
git push origin v1.0.4-beta

# 5. 镜像到 GitHub（见第五节）

# 6. 建 Release：正文取 CHANGELOG 对应小节，勾选 prerelease
```

发布前检查：

- [ ] `python tools/check_secrets.py --history` 退出码为 0
- [ ] `git status` 干净，没有 `aster_soul.json` / `aster_cloud.db` / `agent.log` 被跟踪
- [ ] `git log -p` 里没有令牌、密钥、`.env`
- [ ] 标签指向的提交与 `main` 一致
- [ ] 两端的 `main` 和标签最终指向同一个提交

### 发布前扫描器

`tools/check_secrets.py` 会查三类东西：

| 范围 | 查什么 |
|---|---|
| 工作区 | 凭据形态（GitHub/OpenAI/AWS/Slack 令牌、私钥块、URL 内嵌账密、Basic 认证头）+ 敏感文件名（`aster_soul.json`、`*.pem`、`.env`…） |
| git 历史 | 所有提交里新增过的凭据行（`--history`） |
| 索引 | 已被 `git ls-files` 跟踪的敏感文件 |

- 命中只显示掩码（前 4 位 + 后 2 位），不会把密钥再打印一遍；
- 文档里的示例写法（`<token>`、`${TOKEN}`、`your_xxx`、`****`）不会误报；
- 退出码 1 可以直接当 pre-push 钩子用：

```bash
# .git/hooks/pre-push（自己本地加，不进仓库）
#!/bin/sh
python tools/check_secrets.py --history || exit 1
```

**扫描命中怎么办**：还没提交 → 删掉再提交；已经提交但没推送 → 改提交；已经推送 → 按第六节处理（先撤销凭据，再清历史）。

## 四、凭据生命周期：输入 → 使用 → 销毁（一次性）

**原则：敏感凭据只用一次，用完立刻撤销；下次发布重新输入。** 有效期设 7 天只是兜底，不是要留 7 天。

```
输入（临时提供）
   ↓
使用（一条命令 / 一次 API 调用，凭据只在进程内存里）
   ↓
销毁（立刻撤销，并清理系统凭据管理器里的历史条目）
   ↓
确认（撤销后验证已失效、本地无残留）
   ↓
下次需要 → 重新输入
```

### 1. 输入

- 只在**当次发布**时提供，不提前给、不长期保存。
- 令牌权限压到最小：单仓库 + 只读/读写必要的字段（见第二节）。
- 不接受账号密码；密码只用于网页登录。

### 2. 使用（不落盘）

```bash
# 只在当次 shell 里存在，命令结束即 unset
export GIT_TOKEN='<一次性令牌>'
git push "https://<用户名>:${GIT_TOKEN}@gitee.com/<owner>/<repo>.git" main
unset GIT_TOKEN
```

不要写进：`git config`、remote URL、脚本文件、`.env`、CI 配置、Issue/PR/聊天记录。

### 3. 销毁（立刻做，不等到过期）

销毁动作由**凭据所有者**在平台后台执行；执行发布的一方负责四件事：

1. 只在内存里用一次，命令结束立即清除环境变量；
2. 给出精确的撤销路径（下表），不模糊；
3. 撤销后**验证旧凭据已失效**（再请求一次应当 401/403，而不是还能用）；
4. 检查本机无残留。

| 平台 | 撤销路径 |
|---|---|
| Gitee 私人令牌 | 设置 → 私人令牌 → 找到该条 → 删除 |
| Gitee 部署公钥 | 仓库 → 管理 → 部署公钥 → 删除 |
| GitHub Fine-grained PAT | Settings → Developer settings → Personal access tokens → 找到该条 → Delete |
| GitHub Deploy key | 仓库 → Settings → Deploy keys → Remove |

撤销后清掉本机可能残留的历史条目（Windows）：

```powershell
cmdkey /list | findstr /i "gitee github"     # 有就删
cmdkey /delete:git:https://gitee.com
cmdkey /delete:git:https://github.com
```

### 4. 确认（每次发布后做，30 秒）

- [ ] 平台上该令牌/公钥已不存在（列表里看不到）
- [ ] 用旧令牌再推一次应当被拒（401/403），而不是成功
- [ ] `git config --list --show-origin | grep -i credential` 无令牌
- [ ] `.git/config` 的 remote URL 里没有 `@`
- [ ] 无 `_netrc` / `.git-credentials` / 临时 askpass 脚本残留
- [ ] 工作区没有 `*.token` / `*.pem` / `.env`

### 5. 下次发布

重新申请、重新输入。历史上不保留任何可复用的凭据。

## 五、两端同步策略

按省心程度排序：

1. **平台镜像（最省事）**：如果账号支持 Gitee 仓库镜像（仓库 → 管理 → 仓库镜像管理），配置一次推送到 GitHub，之后只推 Gitee。凭据只存在平台后台。
2. **一次推两个远端**：本地配置两个 remote，发布时各推一次。需要两份短期令牌，但都在本地用完即弃。
3. **不做自动同步**：只在 Gitee 发布，GitHub 按需手动同步（版本差异要在 README 里说明）。

不建议用 GitHub Actions 反向拉 Gitee：跨境网络不稳定，失败率比收益高。

## 六、凭据泄露了怎么办

1. **先撤销，再排查**：删令牌、删部署公钥、改密码、检查是否开了二步验证。
2. 看两端的近期活动：推送记录、Token 列表、Deploy keys、登录设备。
3. 审计提交历史里有没有凭据：

   ```bash
   git log -p --all | grep -nE 'ghp_|github_pat_|access_token|api[_-]?key' 
   ```

4. 万一凭据进过提交：撤销凭据（这一步最关键）→ 用 `git filter-repo` 清理历史 → 强推 → 通知协作者重新克隆。
5. 记录一笔：什么时间、哪条凭据、怎么泄露、后续怎么防。

## 七、本地运行数据

`aster_soul.json`、`aster_memory.json`、`aster_cloud.db`、`agent.log`、`training_data.jsonl` 里有 API Key 和个人记忆，**已经在 `.gitignore` 里**。打包或求助时只发代码，不发这些文件。
