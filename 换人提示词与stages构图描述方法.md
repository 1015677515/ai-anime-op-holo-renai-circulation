# 换人提示词通用技巧与 stages 构图描述方法

> 本文档总结本项目（MiniMax H3 动漫 OP 换角色）中，一采/二采提示词编写的核心技巧。
> 所有结论均来自 28 段实测，每条都标注了对应镜头与失败案例。

---

## 一、换人提示词通用技巧

### 1.1 先确认参考图，再写提示词

**这是最重要的一条。** 一采画错（服装错、鞋子崩、部件变形），90% 的原因是参考图问题，不是提示词问题。

排查顺序（务必按此顺序，不要跳步）：

```
1. 参考图尺寸够不够？
   - 129×395 的图 → 鞋子只有约 25×25 像素 → 运动时必崩
   - 1152×864 的图 → 各部件细节充足 → 稳定
   经验：参考图每个关键部件至少 100×100 像素

2. 参考图的服装与目标镜头一致吗？
   - 参考图是敞开夹克 → 模型画出夹克，与原片的短袖衬衫不符
   - 参考图是短袖衬衫+口袋 → 模型画出正确服装

3. 步数是否真的生效？（API 提交时核对，别信 switch 节点）
4. LoRA 强度是否与步数匹配？（8step LoRA 跑 20 步会过采样）
5. 最后才怀疑提示词描述
```

**实测案例**：S20 男主。前两次用 `horo_male_roran_sil.png`（129×395，敞开夹克），鞋子在运动帧崩坏（肉色+粉色斑块）。第三次换成 `male_silhouette_brown.png`（1152×864，短袖衬衫+深色靴），一采直接画对，二采无需补救。

### 1.2 双人换角色必须绑定两张参考图

原片有两个角色时要换人，必须分别指定身份参考：

```
<Picture 1> is the identity reference for the girl on the left: it defines her
            face, hair, wolf ears, outfit colours and proportions.
<Picture 2> is the identity reference for the young man on the right: it defines
            his hair, shirt, trousers, boot shape and overall tone.
```

**要点**：
- 每张参考图明确绑定一个角色，描述它"定义了什么"
- 不要用同一张图绑定两个角色
- 参考图的服装必须与目标镜头一致，不能用"通用版"

### 1.3 否定词必须转正面陈述

MiniMax H3 用 BasicGuider（cfg=1.0），**没有负面分支**。提示词里出现 `no` / `not` / `without` 会被反向强化成"要这个"。

| ❌ 错误写法 | ✅ 正确写法 |
|---|---|
| `no motion blur` | `each contour resolves as one crisp line` |
| `without lifting her feet` | `her brown ankle boots stay planted on the same spot` |
| `not cropped` | `her whole figure stays fully inside the frame` |

**唯一例外**：当否定表达的是"物理约束"而非"不要什么"时，可以保留。例如 `without lifting her feet`（脚不离地）是动作约束，去掉会变"抬脚"。但即便如此，也应优先改写成正面陈述。

### 1.4 提示词不得出现原片角色色值

**铁律**：提示词里不能写原片角色的 RGB 色值，否则出片会被污染回原色。

- ❌ `her hair is RGB 178 130 85`（原片角色色）
- ✅ `her hair is a mid chestnut-brown`（定性描述）

颜色只描述**目标角色**的色值，且用"around RGB"而非精确值，给模型留余量。

### 1.5 提示词必须按实际画面写，不能照抄一采

一采 prompt 写的是"设计要求"，模型实际画的不一定一样。写二采 prompt 前**必须抽帧确认实际画面**。

推荐抽帧命令：

```bash
# 均匀抽 16 帧，8列×2行
ffmpeg -i input.mp4 -vf "select='not(mod(n,12))',scale=400:-1,tile=8x2" -frames:v 1 grid.png

# 变化快的段落抽更密
ffmpeg -i input.mp4 -vf "select='not(mod(n,8))',scale=400:-1,tile=6x4" -frames:v 1 grid.png
```

**本项目发现的一采 prompt 与实际画面不符的案例**：

| 段 | 一采 prompt 写的 | 实际画面 |
|---|---|---|
| S15 | 下落中逐渐显现全身 | 前 3.5 秒下半身特写，后 4.5 秒才全身向右跑 |
| S16 | 站着，双臂横伸 | 从下往上逐渐显现（腿→裙→上身→全身）|
| S20 | 十字"holds that shape to the last frame" | 十字向左移动并滑出画面 |
| S21 | 粉块"covers about a quarter, widens slowly" | 6.2%→32%→16.9%→12.8%→34.3% 波浪式 |
| S22 | 背景 mint-green/pink/blue-violet | 实为米黄→浅蓝→薄荷绿 |
| S22 | 首镜 0.667 秒 | 实为 0.125 秒（n=3 就切）|

### 1.6 一采与二采的语境差异

| 项 | 一采 | 二采 |
|---|---|---|
| 源视频 | 原片（未换人）| 一采成品（已换人）|
| 换人叙述 | 需要写 `is replaced by` | **不能写**，会重复换人 |
| `<Subject 1>` | 描述原片角色 | 描述**已换好的画面** |
| retention | 部分保留原片特征 | `fully_preserved ... exactly as in <Video 1>` |

**二采 prompt 改写三处**：
1. `summary` 去掉 `is replaced by`
2. `<Subject 1>` 描述已换好的画面（赫萝+其他角色）
3. `retention_analysis` 改为 `fully_preserved ... exactly as in <Video 1>`

**二采不救的情况**：
- ❌ 局部细节错误（鞋子崩、手崩、配件崩）→ 一采 latent 里已错，低 sigma 重绘不会推翻
- ❌ 时间维动作错误（该走的不走、该停的不停）→ 动作是结构，sigma 0.7 改不了
- ✅ 能救：整体锐度、轻微色偏、噪点、细微拖影

**结论：二采是锦上添花，不是雪中送炭。一采必须一开始就画对。**

---

## 二、stages 描述构图变化的具体方法

### 2.1 为什么 stages 描述很重要

MiniMax H3 的时间维理解依赖提示词里的时间阶段描述。stages 写得准，模型按阶段生成动作；写得不准，模型会乱加动作或漏掉阶段。

**本项目踩过的坑**：S20 一采 prompt 写"十字保持到最后一帧"，实际画面是十字左移滑出。二采照着这个写，导致十字运动方向错误，横纹加重。

### 2.2 标准格式

每个 stage 用固定句式，包含**时间区间**和**画面变化**：

```
Then, during 00:0X.XXX-00:0Y.YYY, <画面变化描述>.
```

**格式要点**：
- 时间区间用 `00:MM.SSS` 格式，精确到毫秒
- 每段一个 `Then, during ...` 开头
- 结尾用句号，与下一段自然衔接
- 最后一个 stage 描述到末帧

### 2.3 时间区间的确定方法

**方法一：均匀抽帧看变化**

```bash
# 每 6 帧抽一帧，5列×5行=25 帧，覆盖 150 帧（6.25 秒）
ffmpeg -i input.mp4 -vf "select='not(mod(n,6))',scale=256:-1,tile=5x5" -frames:v 1 grid.png
```

看 25 帧网格，找出画面变化的分界帧，换算成时间：

```
帧 30 → 30/24 = 1.25 秒
帧 60 → 60/24 = 2.50 秒
帧 120 → 120/24 = 5.00 秒
```

**方法二：帧差检测找切点**

对快切段落，用帧差找真实切点：

```python
# 相邻帧平均像素差 > 2 倍均值 → 切点
d = np.abs(np.diff(frames.mean(axis=(1,2)).astype(int)))
idx = np.where(d > d.mean() * 2)[0]
```

S22 实测切点：n=3,6,14,17,21,27,46,50,53,61,66,75,78,88,105,111,149,168，共 18 个。

**方法三：区域亮度/像素占比追踪**

对特定元素（如背景色带、人物位置），追踪其在每帧的占比或位置：

```python
# 追踪粉色区域占比
mask = (R>200) & (R-B>10) & (G<230)
ratio = mask.mean()
```

S21 实测粉块占比：n=0 6.2% → n=88 32.0% → n=120 16.9% → n=136 12.8% → n=184 34.3%。是波浪式，不是"缓慢变宽"。

### 2.4 构图变化的四种类型

根据本项目 28 段的总结，构图变化分四类：

#### 类型 A：元素进入/出现

元素从画面外进入，或从无到有生长。

**S20 粉色十字**（实测时间轴）：

| 时间 | 帧 | 画面 |
|---|---|---|
| 0.000–0.250 | 0–5 | 无粉色带 |
| 0.250–1.250 | 6–29 | 水平带从右侧滑入 |
| 1.250–1.750 | 30–41 | 水平带加粗 + 竖带从底部向上生长 |
| 1.750–2.250 | 42–53 | 两带交汇成十字，位置偏右 |
| 2.250–3.500 | 54–83 | 十字整体向左平移，水平带继续加粗 |
| 3.500–4.500 | 84–107 | 十字继续左上移 |
| 4.500–5.250 | 108–125 | 十字移到左侧滑出，右侧只剩水平带 |
| 5.250–6.250 | 126–149 | 水平带下沉变细，末帧只剩底部细线 |

**写法要点**：每个阶段写清楚"从哪边进入""向哪移动""加粗/变细""滑出/消失"。

#### 类型 B：元素移动/平移

元素在画面内平移，位置变化但形态不变。

**S15 人物移动**：前 3.5 秒下半身特写，后 4.5 秒全身向右跑。

**写法要点**：写清楚移动方向（左/右/上/下）、速度（缓慢/快速）、是否贯穿全段。

#### 类型 C：元素形态变化

元素大小、形状、密度变化。

**S21 粉块**：波浪式膨胀—回落—再膨胀，幅度 6%→34%（5.6 倍）。

**写法要点**：写清楚变化模式（单调/波浪）、幅度范围、变化速度。

#### 类型 D：镜头/取景变化

机位、景别、构图切换。

**S16 从下往上显现**：腿→裙→上身→全身，是取景范围逐渐扩大。

**写法要点**：写清楚景别变化顺序（特写→半身→全身）、取景范围如何扩大/缩小。

### 2.5 人物动作的 stages 写法

人物动作要写清楚**姿态、节奏、幅度**，不能只写"站着"或"走动"。

**S20 赫萝动作**（实测）：

```
Her head stays tilted a little to one side with her chin slightly lowered,
held soft and steady for the whole shot.
Her face holds a warm gentle closed-mouth smile with her eyes softly open
toward the camera.
Her arms hang down close to her body and her hands are clasped together low
in front of her hips, one hand resting in the other.
Her shoulders sit slightly raised and stay soft.
Holo keeps a slow unhurried sway in place: her weight shifts gently from one
leg to the other, her knees ease apart and together about once a second,
her brown ankle boots stay planted on the same spot.
```

**要点**：
- 头部姿态（偏头、下巴、表情）
- 手部动作（交握位置、手指状态）
- 身体节奏（重心转移频率、膝盖开合）
- 约束条件（脚不离地）

**S20 男主踏步**：

```
The young man steps slowly in place for the whole shot in one steady unhurried
rhythm: his feet lift a little off the ground and come back down one after the
other at about one step every half second, his knees bend slightly with each
step, his boots land on the same spot every time.
```

**要点**：踏步节奏（每 0.5 秒一步）、落点固定、膝盖弯曲幅度。

### 2.6 背景/环境元素的 stages 写法

背景元素要写清楚**颜色、位置、运动、密度**。

**S22 背景色三段切换**（实测）：

| 时间段 | 背景色 | 文字色 |
|---|---|---|
| 0–1.9 秒 | 米黄 RGB 243 243 227 | 粉字 |
| 1.9–4.0 秒 | 浅蓝 RGB 208 228 236 | 蓝字 |
| 4.0–8.0 秒 | 薄荷绿 RGB 210 239 225 | 粉字 |

**写法要点**：
- 背景色分段写，每段一个颜色
- 文字色与背景色对应，不能笼统写"粉色文字"
- 色值用 `around RGB` 而非精确值

**S22 面板网格分裂**（末段）：

```
2×2 → 3列×2行 → 3×3 → 4×4
```

**写法要点**：写清楚网格的列数和行数如何变化，每阶段一个。

### 2.7 横纹/纹理约束的写法

大面积平坦背景容易产生横纹，需要在提示词里明确约束。

**正面陈述约束**：

```
Every horizontal row of the background carries the same tone as every other row,
so the white reads as one continuous even surface from the top of the frame to the bottom.
```

**要点**：用"每一行颜色一致"的正面陈述，而不是"没有横纹"的否定表述。

### 2.8 stages 数量与时长的平衡

- **短段（≤107 帧，≤4.5 秒）**：3–4 个 stages
- **中段（108–158 帧，4.5–6.5 秒）**：4–6 个 stages
- **长段（192 帧，8 秒）**：6–8 个 stages

**不要过度细分**：每个 stage 至少持续 0.2 秒（5 帧），太短的 stage 模型无法理解。

**不要过于笼统**：整个镜头只写 1–2 个 stage，模型会漏掉中间变化。

---

## 三、校验清单

写完提示词后，按此清单逐项检查：

| 检查项 | 方法 | 不通过的后果 |
|---|---|---|
| 参考图是否绑定正确 | 核对 `<Picture 1>`/`<Picture 2>` | 服装错、部件崩 |
| 否定词是否转正面 | 全文搜索 `no/not/without` | 反向强化，画面变差 |
| 是否含原片角色色值 | 全文搜索 `RGB 178 130 85` 等 | 出片被污染回原色 |
| 时间轴是否与实际画面一致 | 抽帧对比 | 动作/运动方向错误 |
| stages 是否覆盖全段 | 末时码 = 总时长 | 末段内容缺失 |
| 人物动作是否写全 | 核对姿态/节奏/幅度 | 动作僵硬或错误 |
| 背景元素是否分段写 | 核对色段/文字色 | 背景色错误 |

---

## 四、核心结论

1. **参考图是第一优先级**，比提示词重要。90% 的一采问题出在参考图。
2. **提示词必须按实际画面写**，不能照抄一采。写前必抽帧。
3. **stages 描述要精确到时间区间和画面变化**，每个阶段一个 `Then, during ...`。
4. **否定词必须转正面**，这是 H3 的 cfg=1.0 特性决定的。
5. **二采救不了细节错误和动作错误**，一采必须一开始就画对。
