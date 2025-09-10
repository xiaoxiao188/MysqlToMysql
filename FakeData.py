import argparse
from configparser import ConfigParser
from datetime import datetime
from faker import Faker
import os

import pymysql
from faker.providers import internet


class FakerTest:
    def __init__(self):

        self.config = ConfigParser()
        self.config.read(os.path.join(os.path.dirname(__file__), 'config.conf'))

        parse = argparse.ArgumentParser()
        parse.add_argument('-n', '--num',type=int, required=False, default=5000)
        parse.add_argument('-s', '--split',type=int, required=False, default=10000)
        self.args = parse.parse_args()

        self.source_conn,self.source_cursor = self.init_conn('source')
        self.target_conn,self.target_cursor = self.init_conn('target')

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

    @staticmethod
    def create_table(cursor):

        sql = """
        create table if not exists faker_test (
            id bigint not null primary key,
            name varchar(100) not null,
            age int not null,
            email varchar(100) not null,
            phone varchar(11) not null,
            province varchar(10),
            city varchar(100) not null,
            address varchar(100) not null
        )
        """

        cursor.execute(sql)

    def faker_data(self):

        faker = Faker(locale='zh_CN')

        members = []
        for _ in range(self.args.num):
            name = faker.name()
            age = datetime.now().year - faker.date_of_birth(minimum_age=18, maximum_age=60).year
            email = faker.email()
            phone = faker.phone_number()
            province = faker.province()
            city = faker.city()
            address = faker.address()

            members.append((name,age,email,phone,province,city,address))

        return members

    def insert_data(self, data):

        sql = """
              insert into faker_test(name,age,email,phone,province,city,address) 
              values (%s,%s,%s,%s,%s,%s,%s)
              """

        self.source_cursor.executemany(sql, data)
        self.source_conn.commit()

    def close(self):
        self.source_conn.close()
        self.target_conn.close()

    def main(self):
        self.create_table(self.source_cursor)
        members = self.faker_data()
        self.insert_data(members)
        self.close()

if __name__ == '__main__':
    ft = FakerTest()
    ft.main()

