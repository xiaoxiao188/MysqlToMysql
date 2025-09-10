import argparse
from configparser import ConfigParser
from datetime import datetime
import logging
from math import ceil
import os

import pymysql


class ExportDataTest:
    def __init__(self):
        self.config = ConfigParser()
        self.config.read(os.path.join(os.path.dirname(__file__), 'config.conf'))

        self.source_conn, self.source_cursor = self.init_conn('source')
        self.target_conn, self.target_cursor = self.init_conn('target')

        self.args = self.init_args()
        self.logger = self.custom_logger()

    @staticmethod
    def init_args():
        parse = argparse.ArgumentParser()
        parse.add_argument('-c', '--create', type=bool, choices=[True, False], required=False, default=False)
        parse.add_argument('-p', '--prefix', type=str, required=False)
        parse.add_argument('-s', '--suffix', type=str, required=False)
        parse.add_argument('-o', '--offset', type=int, required=False, default=1024)
        args = parse.parse_args()

        return args

    @staticmethod
    def custom_logger():
        # 获取当前日期
        cur_date = datetime.now().strftime('%Y-%m-%d')

        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        # 创建 info 日志处理器
        info_path = os.path.join(os.path.dirname(__file__), f'log/{cur_date}_info.log')
        info_handler = logging.FileHandler(info_path, encoding='utf-8')
        info_handler.setLevel(logging.INFO)
        info_handler.setFormatter(formatter)

        # 创建 error 日志处理器
        error_path = os.path.join(os.path.dirname(__file__), f'log/{cur_date}_error.log')
        error_handler = logging.FileHandler(error_path, encoding='utf-8')
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)

        # 创建 logger
        logger = logging.getLogger()
        logger.setLevel(logging.INFO)
        logger.addHandler(info_handler)
        logger.addHandler(error_handler)

        return logger

    def init_conn(self, section):

        conn = pymysql.connect(
            host=self.config.get(section, 'host'),
            port=self.config.getint(section, 'port'),
            user=self.config.get(section, 'user'),
            passwd=self.config.get(section, 'passwd'),
            database=self.config.get(section, 'db'),
            charset='utf8'
        )

        cursor = conn.cursor()

        return conn, cursor

    def query_tables(self):

        include_tables = self.config.get('extend', 'include_tables')
        exclude_tables = self.config.get('extend', 'exclude_tables')

        if include_tables:
            where = "and TABLE_NAME in ('" + "','".join(include_tables.split(',')) + "')"
        elif exclude_tables:
            where = "and TABLE_NAME not in ('" + "','".join(exclude_tables.split(',')) + "')"
        else:
            where = 'and 1=1'

        sql = f"""
              select TABLE_SCHEMA, TABLE_NAME
              from information_schema.TABLES
              where TABLE_SCHEMA = 'demo'
                  {where}
              """

        self.source_cursor.execute(sql)
        tables = self.source_cursor.fetchall()

        return tables

    def query_columns(self, db, tbl):
        sql = f"""
              select COLUMN_NAME
              from information_schema.COLUMNS
              where TABLE_SCHEMA = '{db}'
              and TABLE_NAME = '{tbl}'
              order by ORDINAL_POSITION
              """

        self.source_cursor.execute(sql)
        res = self.source_cursor.fetchall()

        columns = ','.join([_[0] for _ in res])

        return columns

    def query_ddl(self, db, tbl):
        sql = f"""
        show create table {db}.{tbl}
        """
        self.source_cursor.execute(sql)
        ddl = self.source_cursor.fetchone()[1]

        return ddl

    def query_data(self, offset, db, tbl, columns):
        sql = f"""
        select {columns} from {db}.{tbl}
        limit {offset},{self.args.offset}
        """

        print(sql)
        self.source_cursor.execute(sql)
        records = self.source_cursor.fetchall()

        return records

    def query_source_records(self, db, tbl):
        sql = f"""
        select count(1) from {db}.{tbl}
        """

        self.source_cursor.execute(sql)
        total = self.source_cursor.fetchone()[0]

        return total

    def insert_data(self, data, tbl, columns):

        table_name =  tbl
        if self.args.prefix:
            table_name = f'{self.args.prefix}_{tbl}'

        if self.args.suffix:
            table_name = f'{tbl}_{self.args.suffix}'

        insert_data = ','.join(['%s' for _ in columns.split(',')])

        sql = f"""
              insert into {table_name}({columns})
              values ({insert_data})
              """

        self.target_cursor.executemany(sql, data)

    def query_target_table_reconds(self, tbl):

        sql = f"""
        select count(1) from {tbl}
        """

        self.target_cursor.execute(sql)
        records = self.target_cursor.fetchone()[0]

        return records

    def full_data_export(self, db, tbl):

        source_records = self.query_source_records(db, tbl)
        total = ceil(source_records / self.args.offset)

        columns = self.query_columns(db, tbl)

        for page in range(total):
            offset = self.args.offset * page
            data = self.query_data(offset, db, tbl, columns)
            self.insert_data(data, tbl, columns)
            self.logger.info(f'第{page + 1}批数据已提交')

        self.target_conn.commit()

        targer_records = self.query_target_table_reconds(tbl)
        self.logger.info(f'{tbl}数据表已成功同步到目标库,记录数如下:源库{source_records},目标库{targer_records}')

    def query_target_table_exist(self, tbl):

        db = self.config.get('target', 'db')
        sql = f"""
            select count(1) from information_schema.TABLES where TABLE_SCHEMA = '{db}' and TABLE_NAME = '{tbl}'
            """
        self.target_cursor.execute(sql)
        res = self.target_cursor.fetchone()[0]

        return res

    def create_table(self, ddl):

        self.target_cursor.execute(ddl)
        self.target_conn.commit()

    def close(self):
        self.source_cursor.close()
        self.source_conn.close()

        self.target_cursor.close()
        self.target_conn.close()

    def main(self):

        tables = self.query_tables()

        for row in tables:

            db = row[0]
            tbl = row[1]
            self.logger.info(f'开始同步【{db}.{tbl}】数据')

            is_exist = self.query_target_table_exist(tbl)
            if is_exist:
                self.logger.warning('目标表已存在跳过同步')
                continue

            ddl = self.query_ddl(db, tbl)
            self.create_table(ddl)
            self.full_data_export(db, tbl)

        self.logger.info('数据同步完成')
        self.close()


if __name__ == '__main__':
    export = ExportDataTest()
    export.main()
