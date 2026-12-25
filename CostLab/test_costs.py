import unittest
from zipfile import ZipFile
import csv
import io

from costs import HERE, PRODUCTS, Line, ceiling_price, part_path, read_csv, summary, unit_cost


class CostTests(unittest.TestCase):
    def test_highest_offer_is_safe_to_the_cent(self):
        for p in PRODUCTS:
            for count in (1, 5, 10):
                for target in (20, 25, 30):
                    with self.subTest(product=p.name, count=count, target=target):
                        limit = ceiling_price(target, count, p.incoming, p.label, p.extra)
                        paid = unit_cost(limit+p.extra, p.incoming, p.label, count)
                        over = unit_cost(limit+.01+p.extra, p.incoming, p.label, count)
                        self.assertLessEqual(paid, target+1e-8)
                        self.assertGreater(over, target+1e-8)

    def test_order_whole_packs_and_count_packaging_only_on_good_units(self):
        pack = Line('辅料', '绝缘', '1包', 10, 4)
        self.assertEqual(pack.each(1), 10)
        self.assertEqual(pack.each(5), 4)
        self.assertEqual(unit_cost(12, 6, 2, 5, wage=30, reject=.25, setup=5), 23)
        with self.assertRaises(ValueError):
            unit_cost(12, 6, 2, 0)

    def test_current_source_coverage_and_non_substitutes(self):
        data = summary()
        self.assertEqual(len(data), 10)
        for item in data:
            p, pr = item['info'], item['prices']
            for count in (1, 10):
                if p.reference is None or p.minimum > count:
                    self.assertIsNone(pr[count]['oem'], p.name)
            self.assertLessEqual(pr['lean']['grams'], pr['base']['grams'], p.name)
            self.assertLessEqual(pr['lean']['hours'], pr['base']['hours'], p.name)
            self.assertGreater(pr[1]['hardware'], 0, p.name)
        rat = data[8]['lines']
        self.assertTrue(any(row.group == '底车' and row.baseline > 0 for row in rat))
        self.assertFalse(any('下载器' in row.name for row in rat))

    def test_shop_sheet_and_pilot_archive_match_the_slice_results(self):
        from build import FDM, PRINT_REQUEST, TRIAL
        source = {(int(r['编号']), r['零件']): r for r in read_csv(HERE/FDM)}
        orders = read_csv(HERE/PRINT_REQUEST)
        self.assertEqual(len(orders), len(source))
        with ZipFile(HERE/TRIAL) as z:
            sheet = csv.DictReader(io.StringIO(z.read('首件订单.csv').decode('utf-8-sig')))
            self.assertEqual(list(sheet), [r for r in orders if r['首轮数量'] == '1'])
            for row in orders:
                number = int(row['目录'][:2])
                name = row['文件']
                spec = source[number, name]
                self.assertEqual(row['顶底层数'], spec['顶底层'])
                self.assertEqual(row['填充率'], spec['填充%']+'%')
                self.assertEqual(row['交期 / 实际克重 / 单独加工费'], '')
                self.assertIn(row['预估单件g（含支撑）'], [spec['常规g'], spec['试省g']])
                if row['首轮数量'] == '1':
                    self.assertEqual(z.read(row['目录']+'/'+name), part_path(number, name).read_bytes())


if __name__ == '__main__':
    unittest.main()
