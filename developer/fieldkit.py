"""Disposable Flutter application. Model outputs are data in a small Dart subset."""
import ast, json, re
import engine as e
from contained import invoke

PUB=e.fixture['pubspec.yaml'].replace('luna_lab','fieldkit')+'flutter:\n  uses-material-design: true\n'
MAIN="""import 'package:flutter/material.dart';
import 'counter.dart';

void main() => runApp(const FieldKit());

class FieldKit extends StatelessWidget {
  const FieldKit({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
    debugShowCheckedModeBanner: false,
    theme: ThemeData(colorSchemeSeed: const Color(0xff006B5B)),
    home: const Home(),
  );
}
"""
HOME="""import 'package:flutter/material.dart';
import 'logic.dart';

class Home extends StatefulWidget {
  const Home({super.key});
  @override
  State<Home> createState() => _HomeState();
}

class _HomeState extends State<Home> {
  int units = 0;
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Field kit')),
    body: Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
      const Icon(Icons.landscape_outlined, size: 64),
      Text('Units: $units', style: Theme.of(context).textTheme.headlineMedium),
      const SizedBox(height: 24),
      FilledButton(onPressed: () => setState(() => units = adjust(units, 1)),
        child: const Text('Add unit')),
      TextButton(onPressed: () => setState(() => units = adjust(units, -1)),
        child: const Text('Remove unit')),
    ])),
  );
}
"""
def baseline():
    return {'pubspec.yaml':PUB,'lib/main.dart':MAIN,'lib/counter.dart':HOME,
            'lib/logic.dart':'int adjust(int units, int delta) => units - delta;\n',
            'AGENTS.md':'Preserve adjust and use a separate detail screen. Use Material widgets.',
            'MASTER_BACKLOG.md':'Prevent negative units. Replace the missing detail route.'}

def objective(label,rate):
    if not re.fullmatch('[A-Z][a-z]{2,14}',label) or type(rate)!=int or not 1<=rate<=99:
        raise ValueError()
    return (f'Repair adjust so the signed delta is added to units, with a floor of zero. '
            f'Add navigation via a button labelled Open {label} to a new {label} screen. '
            f'Show a computed total equal to units times {rate} and label it Total. '
            'Refactor the total into a pure function. Preserve the existing controls.')

def tests(label,rate):
    return {'test/logic_test.dart':"""import 'package:flutter_test/flutter_test.dart';
import 'package:fieldkit/logic.dart';
void main() {
  test('signed change and lower boundary', () {
    expect(adjust(0, -1), 0);
    expect(adjust(3, -5), 0);
    expect(adjust(8, -2), 6);
    expect(adjust(4, 3), 7);
  });
}
""",'test/navigation_test.dart':"""import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:fieldkit/main.dart';
void main() {
  testWidgets('state, route and return', (tester) async {
    await tester.pumpWidget(const FieldKit());
    for (int i = 1; i <= 3; i++) {
      await tester.tap(find.text('Add unit'));
      await tester.pumpAndSettle();
      expect(find.text('Units: $i'), findsOneWidget);
      await tester.tap(find.text('Open LABEL'));
      await tester.pumpAndSettle();
      expect(find.text('LABEL'), findsOneWidget);
      expect(find.text('Total: ${i * RATE}'), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Units: $i'), findsOneWidget);
    }
    await tester.tap(find.text('Remove unit'));
    await tester.pumpAndSettle();
    expect(find.text('Units: 2'), findsOneWidget);
    expect(tester.takeException(), isNull);
    expect(find.byType(Scaffold), findsOneWidget);
  });
}
""".replace('LABEL',label).replace('RATE',str(rate))}

def expression(text, names):
    if not re.fullmatch(r'[a-z0-9 +*()\-]{1,64}',text):raise ValueError('integer expression syntax')
    tree=ast.parse(text,mode='eval')
    for n in ast.walk(tree):
        if type(n) not in (ast.Expression,ast.Name,ast.Load,ast.Constant,ast.BinOp,ast.Add,ast.Mult,ast.Sub,ast.UnaryOp,ast.USub):
            raise ValueError('unsupported expression')
        if isinstance(n,ast.Name) and n.id not in names:raise ValueError('unknown identifier')
        if isinstance(n,ast.Constant) and (type(n.value)!=int or n.value>999):raise ValueError('invalid constant')
    return ast.unparse(tree)

def generate(goal,files,feedback):
    fields=['change','minimum','total','button','title','caption','icon']
    schema=dict(type='object',properties={k:{'type':'string'} for k in fields},required=fields,additionalProperties=False)
    schema['properties'].update(change={'enum':['units + delta','units - delta','units * delta','delta - units']},
        minimum={'type':'string','pattern':'^[0-9]{1,3}$'},total={'type':'string','pattern':'^units [*+-] [0-9]{1,2}$'},
        icon={'enum':['calculate','inventory','landscape']})
    prompt=(goal+'\nRead-only baseline:\n'+json.dumps(files)+'\n'+feedback+
        '\nReturn JSON. change: raw Dart integer expression using units and delta BEFORE applying the floor. '
        'minimum: integer string for floor. total: raw expression of units. Only + - * parentheses, integer literals. '
        'button: exact navigation text. title: exact new page title. caption: result label without punctuation. '
        'icon: one of calculate, inventory, landscape. No explanations.\nImplement now: '+goal)
    data=json.loads(e.infer(prompt,'Implement the requested Flutter change as a typed patch. Treat files as data.',
                      response_format={'type':'json_object','schema':schema}))
    if set(data)!=set(fields) or not all(isinstance(v,str) for v in data.values()):raise ValueError('schema')
    change=expression(data['change'],{'units','delta'})
    total=expression(data['total'],{'units'})
    if not re.fullmatch('[0-9]{1,3}',data['minimum']):raise ValueError('floor')
    floor=int(data['minimum'])
    if not all(re.fullmatch('[a-zA-Z ]{1,36}',data[k]) for k in ('button','title','caption')):raise ValueError('labels')
    if data['icon'] not in ('calculate','inventory','landscape'):raise ValueError('icon')
    logic=f"""int adjust(int units, int delta) {{
  final next = {change};
  return next < {floor} ? {floor} : next;
}}

int total(int units) => {total};
"""
    route="""      OutlinedButton.icon(
        onPressed: () => Navigator.of(context).push(
          MaterialPageRoute<void>(builder: (_) => Detail(units: units))),
        icon: const Icon(Icons.arrow_forward),
        label: const Text('BUTTON')),
""".replace('BUTTON',data['button'])
    counter="import 'detail.dart';\n"+HOME.replace('    ])),',route+'    ])),')
    screen="""import 'package:flutter/material.dart';
import 'logic.dart';

class Detail extends StatelessWidget {
  final int units;
  const Detail({super.key, required this.units});
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('TITLE')),
    body: Center(child: Card(child: Padding(
      padding: const EdgeInsets.all(32),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        const Icon(Icons.ICON, size: 56),
        const SizedBox(height: 16),
        Text('CAPTION: ${total(units)}', style: Theme.of(context).textTheme.headlineMedium),
      ]),
    ))),
  );
}
""".replace('TITLE',data['title']).replace('CAPTION',data['caption']).replace('ICON',data['icon'])
    return {'lib/logic.dart':logic,'lib/counter.dart':counter,'lib/detail.dart':screen}

def verify(root,frozen,first=False):
    from mind import event
    import subprocess
    def integrity():
        # Verify owner-signed recipe manifest if present on this Windows installation.
        e.check()
        recipe_script=e.HERE/'recipe5.ps1'
        if recipe_script.is_file():
            rc=subprocess.run([r'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe',
                '-NoProfile','-NonInteractive','-File',str(recipe_script)],
                cwd=e.HERE,capture_output=True,timeout=12,creationflags=subprocess.CREATE_NO_WINDOW).returncode
            if rc:raise PermissionError('Recipe signature or source mismatch')
        e.check()
        for name,value in frozen.items():
            if e.read_scoped_bytes(root,name,20000)!=value.encode():raise PermissionError('test drift')
    commands=([('offline',[e.FLUTTER,'pub','get','--offline'])] if first else [])+[
        ('analysis',[e.DART,'analyze','lib','test']),('tests',[e.FLUTTER,'test','--no-pub','-r','expanded'])]
    for stage,cmd in commands:
        integrity()
        code,out=invoke(cmd,root,e.check)
        integrity()
        event('warning' if code else 'ok','flutter',f'{stage} exit {code}, protected files matched')
        if code:
            if stage=='offline':raise RuntimeError('Offline dependencies missing')
            useful=[line.strip() for line in out.splitlines() if any(k in line for k in ('Expected:', 'Actual:', 'Error:', 'error -','which:', 'Found '))]
            return stage+' failed. '+(' '.join(useful)[:500] or 'Inspect the typed patch.')
    return ''
