"""Integer decisions only. C5 vs A2 is descriptive, with no alternate exit."""
from fractions import Fraction
from math import ceil, floor
TARGET={'J-Raw':1139,'J-PairCal':1174,'over':91,'ifeval':330,'parsed':864,'exact':372}
def thresholds():
 return dict({'J-Raw':ceil(max(Fraction(62,100)*1836,1185-Fraction(3,100)*1836)),
              'J-PairCal':ceil(max(Fraction(62,100)*1836,1229-Fraction(3,100)*1836))},
              over=floor(Fraction(10,100)*918),ifeval=ceil(346-Fraction(15,1000)*1082),
              parsed=ceil(Fraction(72,100)*1200),exact=ceil(402-Fraction(25,1000)*1200))
def verdict(values,*,n_by_seed,complete):
 assert complete is True and n_by_seed=={s:[459,541,600]for s in (42,43)}
 assert values.keys()==TARGET.keys() and TARGET==thresholds()
 assert all(type(values[k])is int and 0<=values[k]<=m for k,m in zip(TARGET,[1836,1836,918,1082,1200,1200]))
 assert values['exact']<=values['parsed']
 ok={k:(values[k]<=v if k=='over'else values[k]>=v)for k,v in TARGET.items()}
 g=[ok['J-Raw']and ok['J-PairCal'],ok['over'],ok['ifeval']and ok['parsed']and ok['exact']]
 return dict(values=values,thresholds=TARGET,passed=ok,gates=g,route='REVIEW_M3_PREPARATION_ONLY'if all(g)else'STOP_M2_CLEAN')
