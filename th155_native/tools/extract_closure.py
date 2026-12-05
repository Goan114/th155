"""Export an independent original function as a loadable closure, without rewriting its bytes."""
import argparse
from pathlib import Path

from closure import Closure


def extract(data,name,*,explicit_arguments=False,required_literals=()):
    parsed=Closure(data)
    indexes=[i for i,(key,literals,_) in enumerate(parsed.functions) if key==name.encode('ascii')
             and all(value.encode('ascii')in literals for value in required_literals)]
    if len(indexes)!=1:raise ValueError('selected closure name is missing or ambiguous')
    index=indexes[0]
    if parsed.outer_counts[index] or (parsed.default_counts[index] and not explicit_arguments):
        raise ValueError('selected closure needs parent-bound values')
    # A loaded inner closure has no captured default values. An adapter may
    # supply every parameter explicitly, in which case those values are unused.
    # Outer variables still require the original lexical environment.
    start,end=parsed.function_ranges[index]
    result=data[:18]+data[start:end]+b'LIAT'
    selected=Closure(result)
    begin,finish=selected.function_ranges[0]
    if result[begin:finish]!=data[start:end] or selected.functions[0]!=parsed.functions[index]:
        raise ValueError('selected function bytes differ')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source',type=Path);p.add_argument('name');p.add_argument('output',type=Path)
    args=p.parse_args()
    with args.output.open('xb') as output:output.write(extract(args.source.read_bytes(),args.name))
