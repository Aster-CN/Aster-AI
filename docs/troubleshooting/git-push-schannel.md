# 本机 git 推送失败的两条坑（2026-11-27 实测）

## 一、`schannel: AcquireCredentialsHandle failed: SEC_E_NO_CREDENTIALS (0x8009030e)`

现象：`git ls-remote` / `git push` / `curl https://gitee.com` 全部失败，报

```
fatal: unable to access 'https://gitee.com/...': schannel: AcquireCredentialsHandle failed:
SEC_E_NO_CREDENTIALS (0x8009030e) - 安全包中没有可用的凭证
```

但 `Test-NetConnection gitee.com -Port 443` 是 `True`（网络通，是 TLS 凭据层的问题）。
本机 `D:\Git\etc\gitconfig` 里是 `http.sslbackend=schannel`。

**修法：让 git 改用 OpenSSL 后端**（不改全局配置，只对这一条命令生效）：

```powershell
git -c http.sslBackend=openssl ls-remote origin
git -c http.sslBackend=openssl push origin main
git -c http.sslBackend=openssl push origin v1.0.6
```

改完 `ls-remote` 立刻能列出 `refs/heads/main`，推送也正常。

## 二、沙箱内 `sh.exe: couldn't create signal pipe, Win32 error 5`

现象：在受限沙箱里执行 `git push`，除上面的 TLS 错误外还会看到

```
0 [main] sh (14560) D:\Git\usr\bin\sh.exe: *** fatal error - couldn't create signal pipe, Win32 error 5
```

并且拿不到凭据（`fatal: could not read Username: terminal prompts disabled`，`credential.helper=manager` 也没能顶上）。

**修法：推送这类要访问凭据管理器 + 网络的操作，在完整权限下执行**（本会话用 `danger-full-access`），
配合 `-c http.sslBackend=openssl`，一次就成功。

## 三、一次成功的推送长什么样

```
$ git -c http.sslBackend=openssl push origin main
To https://gitee.com/Aster-home/Aster-AI.git
   4c49167..e9c5bd7  main -> main

$ git -c http.sslBackend=openssl push origin v1.0.6
 * [new tag]         v1.0.6 -> v1.0.6
```

核对：

```powershell
git -c http.sslBackend=openssl ls-remote origin refs/heads/main refs/tags/v1.0.6
```

期望 `refs/heads/main` = 本地 `HEAD`、`refs/tags/v1.0.6` = 本地的 tag 对象（annotated tag 会多一层对象，与 commit 不同是正常的）。

## 四、提醒

- **`git push` 不会上传 Release 附件**：`dist\AsterAI-v1.0.6.zip` 与 2.16 GB 的模型要在 Gitee 网页端「发行版」里手工上传。
- 红区镜像 `D:\Aster_AI\Aster_AI-code\git-code` 不在上述流程里，需要单独申请。
