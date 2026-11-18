# 发布与凭据管理

这份文档只写流程和规则，**不写任何凭据**。仓库里、提交历史里、Issue 里都不该出现令牌。

## 一、三条原则

1. **账号密码不用于自动化**。密码只用于网页登录；命令行推送用令牌或部署公钥。
2. **一次一用，最小权限**：给发布用的令牌只授权发布需要的仓库和权限，有效期设最短（7 天足够）。
3. **用完即撤**：发布完成后撤销令牌，下一版再生成新的。令牌是可抛弃的，密码不是。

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
# 1. 自检
python -m unittest discover -s tests -v
python tests/smoke_gui.py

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

- [ ] `git status` 干净，没有 `aster_soul.json` / `aster_cloud.db` / `agent.log` 被跟踪
- [ ] `git log -p` 里没有令牌、密钥、`.env`
- [ ] 标签指向的提交与 `main` 一致
- [ ] 两端的 `main` 和标签最终指向同一个提交

## 四、命令行里怎么用令牌（不落盘）

**临时环境变量 + 一次性 URL**（不写 config、不进历史）：

```bash
# 在当次 shell 里，用完即关；不要把令牌写进脚本文件
export GIT_TOKEN='<一次性令牌>'
git push "https://<用户名>:${GIT_TOKEN}@gitee.com/<owner>/<repo>.git" main
unset GIT_TOKEN
```

推送后确认没有残留：

```bash
git config --list --show-origin | grep -i credential   # 不应出现令牌
cat .git/config                                        # remote URL 里不应有 @
```

Windows 上如果 Git 用了系统凭据管理器（`credential.helper=manager`），历史条目会长期存在，撤销令牌后记得一并清理：`cmdkey /delete:git:https://gitee.com`。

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
