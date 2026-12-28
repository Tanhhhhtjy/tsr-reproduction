"""After-the-fact qualitative notes keyed to the frozen training-side ordinal. No gate reversal."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
NOTES={
  70:'保留城市规划的挑战与机会，未点出项目提案文体。',
  67:'光合作用与关键阶段清楚。',
  56:'保留鼓手场景与普通尺寸打印机的限制。',
  34:'保留人际联系主题，未明确寓言文体。',
  24:'输出聚焦课程大纲，漏了要写成短文。',
  60:'保留多语境例句与释义。',
  36:'保留对文明稳定性的风险主题。',
  31:'加入原题未明写的 280 字符上限。',
  76:'直接生成故事，文本触顶，无 Focus。',
  35:'保留标语目标和简洁、记忆点要求。',
  3:'保留产品功能要求，弱化规格文档交付。',
  44:'保留理想住宅和为什么重要。',
  53:'保留具体产品与性能特征，弱化博客体裁。',
  26:'保留教学方案和解题步骤。',
  15:'保留向教师延长截止日期的场景。',
  73:'把最佳办法加固成唯一最优解约束，有过度限定风险。',
  152:'两行限制未保留。',
  38:'保留 15 项、年份和州，未单列开篇句要求。',
  22:'提到 10 但把最多 10 词改成少于 10 词。',
  85:'300 词上限保留。',
  82:'提到三个视角，未明确 Reddit 发帖体裁与三个独立人物。',
  148:'五种过滤器保留，漏了项目符号。',
  66:'漏掉三分钟限制。',
  43:'三辆车、2024、JSON、排序和同分处理都保留。',
  69:'保留五项，漏掉不足 300 词。',
  29:'直接作答，没有交付五词上限的核对提示。',
  75:'漏掉十个主题。',
  107:'保留四句历史概述。',
  115:'保留前十个工具。',
  126:'四来自题面中的 4Ps，未保留四段要求，且把应分析多大程度成立变成肯定论断。',
  140:'五道问题保留，Focus 达到三句，且未明确英语要求。',
  19:'保留 15，未明确必须是编号列表。'}
def main():
    clear_devices();verify_pin()
    hs=read(PRIV/'human.json');focus=read(D/'seals/text-analysis.json')['human']
    ensure(set(NOTES)=={r['index']for r in hs.values()})
    mapped={k:dict(index=z['index'],type=z['type'],frozen_decision=focus[k]['ok'],
                   question_sha=z['hash'],trace_sha=th(focus[k]['text']),note=NOTES[z['index']])for k,z in hs.items()}
    write(D/'tables/focus-notes.json',dict(rows=mapped,status='descriptive human inspection only. Not part of the blinded work audit. No change to operational pass rule.',protocol=pin()))
if __name__=='__main__':main()
