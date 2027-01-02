# yororaji's personal dotfiles

macOS (`aarch64-darwin`)
環境を Nix + nix-darwin + Home Manager で宣言的に構築・管理するための dotfiles です。

## Initial Setup

`sudo` 権限と `git`, `curl` が利用できる状態で、以下を実行します。

```bash
curl -fsSL -o bootstrap.sh \
  https://raw.githubusercontent.com/yororaji/dotfiles/main/script/bootstrap.sh
chmod +x bootstrap.sh
./bootstrap.sh
```

Xcode Command Line Tools、Determinate Nix、`~/.config/yororaji/dotfiles/user.toml`、nix-darwin 環境まで一括でセットアップされます。

## Maintenance

`mise run update` で flake の入力と GitHub パッケージを更新します。
更新後は lock を変更せず、Mac 向け GitHub パッケージのビルド定義を評価します。
パッケージに更新がある場合は、従来どおり `nix-update` がビルドも行います。

Home Manager や nix-darwin を含むチェックは `mise run check` で評価できます。
現在のシステム向けのチェックをビルドせずに評価するので、構成を反映する前に実行してください。
PR の CI では引き続き全システムを評価します。

構成を反映するには次のコマンドを実行します。

```bash
mise run rebuild
```

その他のタスク一覧は `mise tasks` で確認できます。

### Build Check (反映なし)

実機へ反映せずにビルドのみ検証する場合は、`user-config` を指定して実行します。

```bash
darwin-rebuild build --impure \
  --flake path:.#${USER}-aarch64-darwin \
  --override-input user-config path:${HOME}/.config/yororaji/dotfiles
```

## 設定パスの移行

standalone 入力の正本は `~/.config/yororaji/dotfiles/user.toml` です。Nix 自体の設定ではなく、この repo が読むユーザー設定なので `nix/` ではなく `dotfiles/` に置きます。

```bash
mise run migrate
```

旧 `~/.config/nix/user.toml` だけが存在するとき、内容・権限を保って新パスへ移動します。旧新の両方がある場合、対象が通常ファイル以外の場合、移動が必要なのに親ディレクトリが symlink の場合は上書きせず停止します。移行済み、または standalone 設定がなければ、変更しなかった理由を1行表示して正常終了します。旧パスを読む fallback や複製は作りません。新規セットアップも旧ファイルがある場合は先に移行を要求します。

private overlay を利用する場合は、両 repo の変更をマージし、両 checkout の `main` を更新してから、**private の `mise run migrate` → public の `mise run migrate` → private の通常の `mise run rebuild` → private の `mise run verify:config-paths`** の順で実行します。private のユーザー設定は引き続き repo 内が正本です。public 側の rebuild は実行しません。

生成済み Git include は private repo の Home Manager が管理します。このタスクは旧 `~/.config/nix/git/` の生成物を移動・削除せず、`nix.conf` や秘密情報にも触れません。standalone だけを使う場合は移行後にこの repo の通常の `mise run rebuild` を実行します。

`mise run test:config-migration` で合成 HOME を使った回帰テストを実行できます。PR の Linux Nix checks でも同じテストを実行します。

## Optional Features

`enabledInstallFeatures` で追加できるオプション機能（Tailscale、LM Studio 等）の詳細は
[docs/optional-features.md](docs/optional-features.md) を参照してください。

## Reusable Outputs

外部 flake（private 設定など）から利用できるよう、`lib.mkDarwinSystem`,
`homeModules.default`, `darwinModules.default` を公開しています。

```nix
{
  inputs.public-config.url = "github:yororaji/dotfiles";

  outputs = { public-config, ... }: {
    darwinConfigurations.my-host = public-config.lib.mkDarwinSystem {
      system = "aarch64-darwin";
      username = "your-user";
      paths = {
        homeDir = "/Users/your-user";
        dotfilesRoot = "/Users/your-user/workspace/repos/github.com/yororaji/dotfiles-private";
        workspacePath = "/Users/your-user/workspace";
        ghqRootPath = "/Users/your-user/workspace/repos";
      };
      gitIdentity = {
        name = "Your Name";
        email = "you@example.com";
      };
      enabledInstallFeatures = [ ];
      secrets = { };
      extraDarwinModules = [ ./nix/darwin/private.nix ];
      extraHomeModules = [ ./nix/home/git-private.nix ];
    };
  };
}
```

- `extraDarwinModules` / `extraHomeModules`
  はベース設定の後ろにマージされます（上書きする場合は `lib.mkForce` 等を使用）。
- Darwin 側には `username`, `enabledInstallFeatures`、Home
  側には `inputs`, `paths`, `secrets`, `gitIdentity` が渡されます。
