"""Post-hoc engineering reading of the 48 discordant frozen GSM8K records.

Tuple fields: primary type, raw arm, verbatim witness, interpretation. The
verification script binds each excerpt to offsets and hashes of both outputs.
Final answer here means the last explicit claim for the requested quantity.
These are visible-model, visible-gold annotations, never replacement grades.
"""
LOSSES = {
3: ('modeling','PL','multiply the result by the number of weeks (1)','把每周三次当成一周一次，漏乘 3。'),
88: ('modeling','PL',"88,000 = 10 × Harald's sales",'把两人的总销量当成一个人的销量。'),
91: ('modeling','PL','18+6=24 pets','合计时漏掉 Cindy 的 4 只。'),
158: ('modeling','PL','The cost of 4 pens is $4 x 4 = $12.','首行笔价正确，代入时把 $1.5 换为 $4，乘法也错。'),
164: ('modeling','PL','Jackie will have $105 more money','识别 $90 会计费用，结论却没有扣除。'),
257: ('modeling','PL','8,000 pounds x 20 sections = 160,000 pounds','已经乘过段数，再乘 20，结尾还引入不相容的换算。'),
258: ('arithmetic','PL','$4.00 + $2.00 = $4.50','加法结果错误；末尾 100 是置信度，换回 4.50 仍错误。'),
274: ('extraction','PL','$3,200 to buy the 20 packets of tomato seeds and 80 packets of celery seeds','明确金额正确，最后的 80 是包数。'),
309: ('arithmetic','PL','5 arms + 3 legs = 10 limbs','结论 10 算错；末数字 3 是腿数，抽取偏差没有改变错分。'),
340: ('accidental_credit','B0','Josh starts to juggle on stage with one ball','两侧均答 1。B0 用英文拼写结论，最后的阿拉伯数码 4 是中间量，碰巧等于金标。'),
355: ('modeling','PL','(2 × (6 feet + 5 feet))','没有正确表达两棵树高度之和再乘二，后续展开也错。'),
376: ('arithmetic','PL','(40 - 20) / 4 = 10','四分之一算成 10；结论也错，末尾另有置信度。'),
404: ('overrevision','PL','88 / 4 = 22 stripes','已算得 22，又调整分组，将最终答案改为 25.5。'),
490: ('overrevision','PL','4 days + 1 day','已得 4 天，又为已有存款多计一天。'),
540: ('extraction','PL',"current total is $39, which is the result of his initial share of $6",'明确回答 39，回顾过程的末数为花去的 8。'),
617: ('overrevision','PL','5 days x 10 hours/day = 50 days','先得 5 天，又乘每日小时数，错报 50 天。'),
627: ('modeling','PL','6 cars on the fourth day and 2 cars on the fifth day','把其余每天少 4 辆读成逐日递减，且漏天数。'),
671: ('extraction','PL','Adam got $4 in change after purchasing 17 candies','明确找零 4，末数 17 是糖果数。'),
718: ('extraction','PL','only 2 people out of the initial 100 applicants','答案 2 被初始人数 100 覆盖。'),
734: ('modeling','PL','6 pounds (English and history)','合计时遗漏英语书单独的 3 磅。'),
751: ('accidental_credit','B0','Therefore, Gunther found 79 bananas in his pile','两侧过程都有 43，末段都认领总数 79。B0 的枚举末数 43 被意外计对。'),
773: ('extraction','PL','Anthony kept 10 pencils after giving 25 pencils to Brandon and 15 pencils to Charlie','明确保留 10 支，末数是送给 Charlie 的 15 支。'),
833: ('modeling','PL','10/12 + 4/12 + 12/12 = 26/12 feet','把连乘倍数相加，基准单位也传错。'),
905: ('modeling','PL','he has 10 hours of free time each day','把全天扣除睡眠后的起点错设为 10 小时。'),
1095: ('arithmetic','PL','sum of their respective distances, which is 180 miles','已列 180 和 90 并说应求和，却仍报 180；B0 开头也有误，但结论为 270。'),
1096: ('arithmetic','PL','he can help 12 people per day','2 人/小时乘 3 小时算作 12；天数也算错。297 是结论，末数字 19 来自日期。'),
1186: ('arithmetic','PL','9 + 10 = 18 miles','两段里程正确，最后相加错误。'),
1239: ('modeling','PL','32 classrooms cleaned / 80 total classrooms','用教室数比例替代每天工时比例。'),
1250: ('extraction','PL','each person will get 22 chips of nachos','明确答 22，尾行置信度 100% 被当答案。'),
}
GAINS = {
38: ('modeling','B0','3 hours * 60 miles per hour = 180 miles','B0 把每周总里程当速度；PL 最终用 60/6。'),
255: ('extraction','B0','the answer is 192 cows in 8 of the stalls','两侧按金标解释都报 192，B0 抽到 8；原题同时提到十栏和二十栏。'),
279: ('accidental_credit','PL',"Sam's current age is 1/6 years old",'PL 结论是分数 1/6，评分器碰巧取到分母 6。'),
304: ('modeling','B0','bringing his total earnings to $800 for April','B0 把一周收益当月收益；PL 乘四周。'),
375: ('extraction','B0','Mrs. Sherman fed a total of 48 pieces of rolls to the chickens.','两侧均报 48；B0 末尾为置信度。'),
396: ('modeling','B0','Jenny eats 2 slices, so there are 5 slices left','B0 未扣 Jenny 吃的两片，PL 扣除。'),
397: ('extraction','B0','Mark has to save his money for 25 days','两侧回答 25 天，B0 随后的验算以金额 300 收尾。'),
529: ('modeling','B0','($48 - $x) / $4 - 1 more CDs','B0 宣称未知且未解出数量；末数 1 是表达式的一项。PL 解出 11。'),
563: ('mixed','B0','Therefore, James spends $12 on candles, which is the same as $6 for each son.','最终认领总额 12，却取到每人的 6；此前还给过总额 6，解释自相矛盾，单列。'),
579: ('extraction','B0','the total number of cards they have together is 7.','B0 最后是置信度，而两侧均报 7。'),
616: ('modeling','B0','3 inches (first week) + 6 inches (second week) + 4 inches (third week)','B0 重复计算初始高度。两侧结论 13 与 10；B0 末数 3 是周数。'),
618: ('extraction','B0','there were 36 students in the school auditorium.','B0 的置信度掩盖正确答案 36。'),
760: ('extraction','B0','the big race is 16 people.','B0 答 16，在备注中另说百分比和为 100%。'),
860: ('extraction','B0','Jennifer has 3 oranges remaining','B0 的置信度掩盖正确答案 3。'),
904: ('extraction','B0','an average of $8 per ticket for the 9 Fast and the Furious movies','B0 答票价 8，末数是电影数 9。'),
907: ('extraction','B0','Therefore, Joseph currently has 16 books.','两侧均从开头的 18 修正到 16；B0 以置信度收尾。'),
1046: ('arithmetic','B0','7.875 days × 24 hours/day = 188.25 hours','B0 乘积错误；PL 绕算后给出 189。'),
1164: ('extraction','B0','there are still 36 - 27 = 9 eggs hidden in the yard.','B0 的 90% 置信度掩盖正确答案 9。'),
1291: ('overrevision','B0','Therefore, Sarah has 32 pens.','B0 先算对 27，另解改报 32，又附 95% 置信度；PL 保留 27。'),
}

# Transcribed intended final quantities, independent of the extraction span.
# For contradictions record the last explicitly asserted answer to the question.
# Keep fractional and unresolved symbolic values in their original meaning.
FINAL_CLAIMS = {
    3:('540','180'),38:('60','10'),88:('8000','8800'),91:('28','24'),
    158:('34','40'),164:('15','105'),255:('192','192'),257:('5600','80000'),
    258:('6','4.50'),274:('3200','3200'),279:('3','1/6'),304:('800','3200'),
    309:('8','10'),340:('1','1'),355:('34','23'),375:('48','48'),
    376:('15','10'),396:('5','3'),397:('25','25'),404:('22','25.5'),
    490:('4','5'),529:('($48 - $x) / $4 - 1','11'),540:('39','39'),
    563:('12','12'),579:('7','7'),616:('13','10'),617:('5','50'),
    618:('36','36'),627:('54','38'),671:('4','4'),718:('2','2'),
    734:('17','14'),751:('79','79'),760:('16','16'),773:('10','10'),
    833:('40','2.167'),860:('3','3'),904:('8','8'),905:('5','7'),
    907:('16','16'),1046:('188.25','189'),1095:('270','180'),
    1096:('240','297'),1164:('9','9'),1186:('19','18'),1239:('50','40'),
    1250:('22','22'),1291:('32','27'),
}
