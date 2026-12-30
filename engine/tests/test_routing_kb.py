"""D-80: workcenter routes from a routing knowledge base, on made-up SAP routing exports (no factory or customer data)."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import routing_kb as K

HEAD = ';Code;Name;DocEntry;Canceled;Object;LogInst;UserSign;Transfered;CreateDate;CreateTime;UpdateDate;UpdateTime;DataSource;U_IsActive;U_Desc2;Code;LineId;Object;LogInst;U_WCCode;U_WCDesc;U_Seq;U_Note\n'
PANEL = [('F-VNR42', 'Veneer Potong Finish', 'Running Saw 1'), ('F-PRS57', 'Bor Vertical', 'Multi Bor 1'), ('F-SDG34', 'Sanding Sisi Tebal', 'Oscilating Sander 1'),
         ('F-PRS99', 'Staging Out Proses', 'Staging Out Proses')]
LEG = [('F-PRA25', 'Potong Premilling', 'Jumping Cross Cut 1'), ('F-PRB26', 'Moulding Finish S4S', 'Moulding 1'), ('F-SDG32', 'Sanding Flat', 'Wide Belt Sander 1')]


def export(path, families):
    with open(path, 'w') as f:
        f.write(HEAD)
        for fam, product, comps in families:
            for i, (comp, steps) in enumerate(comps, 1):
                code = f'{fam}.{i:05d}'
                for j, (wc, desc, note) in enumerate(steps):
                    f.write(f';{code};{comp} {product};1;N;X;1;1;N;2025-01-01;0;2025-01-01;0;I;Y;x;{code};{j};X;1;{wc};{desc};{100 + 10 * j};{note}\n')
    return path


def fams():
    out = []
    for n, cust in enumerate(('AAA', 'BBB', 'CCC', 'DDD', 'EEE', 'FFF')):
        prod = f'Brandname{cust} Model{n} Vanity 60 White'
        comps = [('Panel Samping Kiri', PANEL), ('Panel Samping Kanan', PANEL), ('Kaki Depan', LEG), ('Core Panel Samping Kiri', [('F-VNR34', 'Potong Core', 'Running Saw 2')])]
        out.append((f'SG.{cust}.0001.0001', prod, comps))
    return out


class RoutingKb(unittest.TestCase):
    def setUp(self):
        self.path = export(os.path.join(tempfile.mkdtemp(), '2025'), fams())
        self.kb = K.build([self.path], log=lambda m: None)

    def test_types_are_generic_and_staging_is_left_out(self):
        self.assertIn('PANEL SAMPING', self.kb['types'])
        self.assertIn('KAKI DEPAN', self.kb['types'])
        txt = json.dumps([self.kb['types'], self.kb['generic_words'], self.kb['steps']])
        self.assertNotIn('BRANDNAMEAAA', txt)                     # a customer's word never reaches the component types
        self.assertNotIn('F-PRS99', txt)                          # staging
        self.assertEqual(self.kb['built_from']['families'], 6)

    def test_a_costing_part_gets_its_route_with_shares_and_the_core_joined(self):
        bom = dict(product='#01.999 TEST VANITY 60', parts=[
            dict(id='S1', name='PANEL SAMPING KIRI', role='part', qty=1, mat='m'), dict(id='S2', name='KAKI DEPAN', role='part', qty=2, mat='M'),
            dict(id='S3', name='BATU ALAM', role='part', qty=1, mat='?')])
        rows = {r['id']: r for r in K.for_parts(bom, self.kb)}
        panel = [s['code'] for s in rows['S1']['steps']]
        self.assertEqual(panel, ['F-VNR34', 'F-VNR42', 'F-PRS57', 'F-SDG34'])          # core first, in department order
        self.assertTrue(all(s['share'] == 1.0 for s in rows['S1']['steps']))
        self.assertEqual(rows['S1']['confidence'], 'high')
        self.assertEqual([s['dept'] for s in rows['S2']['steps']], ['Prep A', 'Prep B', 'Sanding'])
        self.assertEqual(rows['S3']['confidence'], 'none')
        self.assertTrue(rows['S1']['references'])

    def test_groups_by_assembly_in_the_costings_order(self):
        rows = [dict(name='RAKITAN A', role='assembly', asm='RAKITAN A'), dict(name='P1', role='part', asm='RAKITAN A'),
                dict(name='LOOSE', role='part', asm=None), dict(name='RAKITAN B', role='assembly', asm='RAKITAN B'), dict(name='P2', role='part', asm='RAKITAN B')]
        g = K.groups(rows)
        self.assertEqual([(n, own['name'] if own else None, [p['name'] for p in ps]) for n, own, ps in g],
                         [('RAKITAN A', 'RAKITAN A', ['P1']), ('RAKITAN B', 'RAKITAN B', ['P2']), ('Loose parts', None, ['LOOSE'])])

    def test_accuracy_is_measured_with_each_family_left_out(self):
        acc = self.kb['accuracy']
        self.assertEqual(acc['families_tested'], 6)
        self.assertGreaterEqual(acc['high']['precision'], 0.9)   # made-up products alike (only the left panel has a core): nearly every step right


if __name__ == '__main__':
    unittest.main()


class CostingWritesRoutes(unittest.TestCase):
    def test_a_costing_writes_workcenter_json_when_a_knowledge_base_is_installed(self):
        import copy, shutil
        sys.path.insert(0, os.path.dirname(__file__))
        import synthetic_pdf as SP
        from test_pdf_sheets import assembly, _set
        from ladder import run_product as RP, settings as ST
        kb = K.build([export(os.path.join(tempfile.mkdtemp(), '2025'), fams())], log=lambda m: None)
        tmp = tempfile.mkdtemp()
        _set(tmp, [assembly('RAKITAN SAMPING', '1 SET', 1), SP.component('PANEL', '1', 'MDF', 15, 300, 640, 2)], 'set.pdf')
        json.dump(dict(name='x', pdf='set.pdf', out='out'), open(os.path.join(tmp, 'product.json'), 'w'))
        was, old = copy.deepcopy(ST.S), K.load
        K.load = lambda std: kb
        try:
            S = RP.run(os.path.join(tmp, 'product.json'))
        finally:
            K.load = old; ST.S.clear(); ST.S.update(was)
        self.assertIsNone(S['blocked'])
        w = json.load(open(os.path.join(tmp, 'out', 'workcenter.json')))
        self.assertEqual({r['name'] for r in w['parts']}, {'RAKITAN SAMPING', 'PANEL'})
        self.assertIn('accuracy', w['knowledge'])
        self.assertEqual(S['routing']['parts'], 2)
        import pdfplumber                                           # the export: A4 landscape (owner, 30 Dec 2026)
        page = pdfplumber.open(os.path.join(tmp, 'out', 'workcenter.pdf')).pages[0]
        self.assertGreater(page.width, page.height)
        self.assertIn('RAKITAN SAMPING', page.extract_text())
