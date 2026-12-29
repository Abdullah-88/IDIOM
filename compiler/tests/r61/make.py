from pathlib import Path
here=Path(__file__).resolve().parent
def example(name):return (here.parent/'r60'/(name+'.idiom')).read_text()
s=example('recur')
a,b=s.split('    routine main')
p=a.split('contains\n')[1]
(here/'mutual.idiom').write_text(a.replace('set to descend','set to ascend')+p.replace('routine descend','routine ascend')+'    routine main'+b)
(here/'matrix.idiom').write_text(example('named').replace('when Missing then','otherwise').replace('when EmptyCase then','otherwise'))
(here/'list.idiom').write_text(example('text').replace('channel of string','channel of list of integer').replace('        send "مرحبا" into outgoing\n        send text of integer n into outgoing','        create mutable xs of type list of integer set to empty list of integer\n        append n into xs\n        send xs into outgoing\n        append n plus 1 into xs\n        send xs into outgoing'))
