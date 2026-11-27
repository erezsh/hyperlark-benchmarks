import os
import sys
from collections import defaultdict


class Widget0:
    """A docstring for widget 0."""

    kind = "widget-0"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 0
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_0(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=0))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget0("w%d" % i, value=i) for i in range(20)]
totals = process_0(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget1:
    """A docstring for widget 1."""

    kind = "widget-1"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 1
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_1(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=1))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget1("w%d" % i, value=i) for i in range(20)]
totals = process_1(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget2:
    """A docstring for widget 2."""

    kind = "widget-2"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 2
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_2(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=2))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget2("w%d" % i, value=i) for i in range(20)]
totals = process_2(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget3:
    """A docstring for widget 3."""

    kind = "widget-3"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 3
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_3(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=3))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget3("w%d" % i, value=i) for i in range(20)]
totals = process_3(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget4:
    """A docstring for widget 4."""

    kind = "widget-4"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 4
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_4(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=4))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget4("w%d" % i, value=i) for i in range(20)]
totals = process_4(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget5:
    """A docstring for widget 5."""

    kind = "widget-5"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 5
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_5(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=5))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget5("w%d" % i, value=i) for i in range(20)]
totals = process_5(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget6:
    """A docstring for widget 6."""

    kind = "widget-6"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 6
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_6(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=6))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget6("w%d" % i, value=i) for i in range(20)]
totals = process_6(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget7:
    """A docstring for widget 7."""

    kind = "widget-7"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 7
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_7(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=7))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget7("w%d" % i, value=i) for i in range(20)]
totals = process_7(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget8:
    """A docstring for widget 8."""

    kind = "widget-8"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 8
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_8(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=8))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget8("w%d" % i, value=i) for i in range(20)]
totals = process_8(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget9:
    """A docstring for widget 9."""

    kind = "widget-9"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 9
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_9(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=9))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget9("w%d" % i, value=i) for i in range(20)]
totals = process_9(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget10:
    """A docstring for widget 10."""

    kind = "widget-10"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 10
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_10(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=10))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget10("w%d" % i, value=i) for i in range(20)]
totals = process_10(widgets)
print(sorted(totals.items()))


import os
import sys
from collections import defaultdict


class Widget11:
    """A docstring for widget 11."""

    kind = "widget-11"

    def __init__(self, name, value=0):
        self.name = name
        self.value = value
        self.tags = []

    def total(self, extra=0):
        acc = self.value + extra
        for i in range(10):
            if i % 2 == 0:
                acc += i * 11
            else:
                acc -= i
        return acc

    def label(self):
        return "{}:{}".format(self.name, self.total())


def process_11(items):
    result = defaultdict(list)
    for w in items:
        key = w.kind
        result[key].append(w.total(extra=11))
    return {k: sum(v) for k, v in result.items()}


widgets = [Widget11("w%d" % i, value=i) for i in range(20)]
totals = process_11(widgets)
print(sorted(totals.items()))

