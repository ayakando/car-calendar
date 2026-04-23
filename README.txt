Render 最速デプロイ用セット

入っているもの
- app.py
- requirements.txt
- render.yaml

手順
1. GitHubで新しい公開リポジトリを作る
2. この3ファイルをアップロード
3. Renderで GitHub連携
4. New + → Web Service
5. そのリポジトリを選ぶ
6. Build Command: pip install -r requirements.txt
7. Start Command: gunicorn app:app
8. Free を選んで Create Web Service

注意
- reservations.csv はローカルファイル保存なので、再デプロイや再起動で消える可能性があります
- まずは見た目確認用の無料テストとして使う想定です
