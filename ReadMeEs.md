docker compose -f docker-compose.yml -f docker-compose.dev.yml --env-file dev.env up -d


# KIBANA用戶(已經不用手動建立了)
bin/elasticsearch-users useradd kibana_system_user -p 123456789 -r kibana_system
# 本地安裝
./bin/elasticsearch-plugin install --batch file:///usr/share/elasticsearch/elasticsearch-analysis-ik-8.16.2.zip

# 傳遞備份的步驟

# 1. 查看有哪些備份
curl -u elastic:123456789 -X GET "http://localhost:9200/_snapshot/_all?pretty"

# 2. 設定名為 my_backup 的備份
curl -u elastic:123456789 -X PUT "http://localhost:9200/_snapshot/my_backup" -H 'Content-Type: application/json' -d'
{
  "type": "fs",
  "settings": {
    "location": "/usr/share/elasticsearch/snapshots", 
    "compress": true
  }
}'

# 3.以 all_index_snapshot 備份 所有index
curl -u elastic:123456789 \
  -X PUT "http://localhost:9200/_snapshot/my_backup/all_index_snapshot" \
  -H 'Content-Type: application/json' \
  -d'
{
  "include_global_state": false,
  "partial": true
}'

# 4. 傳遞至 snapshots 目標機器
sudo rsync -azxvP --delete pefaca_elasticsearch/snapshots/ faca@10.129.128.25:/mnt/hdd1/Projects/pefaca/pefaca_elasticsearch/snapshots/

# 5. 目標機器註冊備份
curl -u elastic:123456789 -X PUT "localhost:9200/_snapshot/my_backup" \
  -H 'Content-Type: application/json' \
  -d '{
    "type": "fs",
    "settings": {
      "location": "/usr/share/elasticsearch/snapshots"
    }
}'

# 6. 恢復備份
curl -u elastic:123456789 -X POST "http://localhost:9200/_snapshot/my_backup/all_index_snapshot/_restore" -H 'Content-Type: application/json' -d'
{
  "indices": "*"
}'

# 常用指令
##  刪除 my_backup 快照
curl -u elastic:123456789 -X DELETE "http://localhost:9200/_snapshot/my_backup"
## 查看有哪些備份
curl -u elastic:123456789 -X GET "http://localhost:9200/_snapshot/_all?pretty"
## 查看備份中有哪些index
curl -u elastic:123456789 -X GET "http://localhost:9200/_snapshot/my_backup/_all?pretty"
## 刪除index
curl -u elastic:123456789 -X DELETE "http://localhost:9200/aefaca"
## 調整水位
curl -X PUT "http://localhost:9200/_cluster/settings" -H 'Content-Type: application/json' -d '{
  "transient": {
    "cluster.routing.allocation.disk.watermark.low": "95%",
    "cluster.routing.allocation.disk.watermark.high": "97%",
    "cluster.routing.allocation.disk.watermark.flood_stage": "98%",
    "cluster.info.update.interval": "1m"
  }
}'


# 建立 kibana_system_user 使用者給
curl -u elastic:123456789 http://localhost:9200

curl -X POST http://localhost:9200/_security/user/kibana_system_user \
  -u elastic:123456789 \
  -H "Content-Type: application/json" \
  -d '{
    "password": "123456789",
    "roles": ["kibana_system"],
    "full_name": "Kibana System User"
  }'


#### 检查集群健康状态 ####
curl -X GET "http://localhost:9200/_cluster/health?pretty"

#### 要查看集群中每个节点的状态，可以使用以下命令：

curl -X GET "http://localhost:9200/_cat/nodes?v"

# 要查看分片的状态，可以使用以下命令：

curl -X GET "http://localhost:9200/_cat/shards?v"

#### 如果您想检查特定索引的状态，可以使用以下命令：
curl -X GET "http://localhost:9200/pefaca/_stats?pretty"