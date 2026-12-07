# 络筒染色纱批台（yarncone）

**所属领域**：应用开发 · 全栈  
**行业**：络筒染色纱批台  
**默认端口**：13611

## 架构要点

- **UI**：主从分栏（左侧纱批列表，右侧批详情 + **垂直染程时间线**），奶油色 + 青绿纺织主题。
- **后端包**：`backend/cones/`、`backend/vats/`、`backend/tension/`、`backend/outbound/`，各含 `service.py`。
- **核心 API**：`/api/cones`、`/api/cones/{id}`、`/api/cones/{id}/timeline`、`/api/cones/{id}/grade`（库页刷色口）、`/api/vats/{vat}/start`、`/api/outbound/sign`。
- **登录**：`yarn01` / `yarn01`（络筒一线）；`sales01` / `sales02`（营业，口令同工号，同样受试样闸约束）

## 本地开发

```bash
cd projects/34-yarncone
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 13611
```

浏览器打开 http://127.0.0.1:13818/

## Docker 一键起

```bash
docker compose up -d --build
```

访问 http://127.0.0.1:13818/

## 测试

```bash
pytest -q
```

## 种子数据

`fixtures/seed.json` 在库空时自动导入（冷启动可见多条纱批与染程事件）。

## 裁切口

见根目录 `CUTS.md` 与 `backend/pending_cuts/`（15 条规则）。其中
`sample_yarn_marked_mass_sale`（试样纱被库页标成量产可售，yarncone-08）已按甲口径落地：
可售等级改写与试样身份校验同一事务，试样纱改级失败、正式可售行不增；
出库签服务与班次看板各自立闸，研发本子不可售在批详情可读。

并发复现脚本：`python3 race_yc_f08_sample_sale.py`（两名营业同时打改级口）。