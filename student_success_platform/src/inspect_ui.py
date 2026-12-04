import re

with open('js/app.js', 'r', encoding='utf-8') as f:
    text = f.read()

classes = set(re.findall(r'classList\.(?:add|remove|toggle)\([\'"]([^\'"]+)', text))
classes.update(re.findall(r'className\s*=\s*[\'"]([^\'"]+)', text))
classes.update(re.findall(r'class=[\'"]([^\'"]+)', text))

print("Classes referenced in app.js:")
for c in sorted(classes):
    print(" ", c)

ids = set(re.findall(r'getElementById\([\'"]([^\'"]+)', text))
ids.update(re.findall(r'id=[\'"]([^\'"]+)', text))
print("\nIDs referenced in app.js:")
for i in sorted(ids):
    print(" ", i)

