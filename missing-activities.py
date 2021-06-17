import cx_Oracle
import fort
import os
import signal
import sys


class OracleDatabase:
    def __init__(self, settings):
        self.settings = settings
        self.cnx = cx_Oracle.connect(user=settings.oracle_username, password=settings.oracle_password,
                                     dsn=settings.oracle_dsn)

    @staticmethod
    def make_dict_factory(cursor):
        col_names = [d[0].lower() for d in cursor.description]

        def convert_row(*args):
            return dict(zip(col_names, args))

        return convert_row

    def q(self, sql, params=None):
        if params is None:
            params = {}
        try:
            with self.cnx.cursor() as c:
                c.execute(sql, params)
                c.rowfactory = self.make_dict_factory(c)
                yield from c
        except cx_Oracle.InterfaceError:
            pass

    def get_presales_automation_activities(self):
        sql = '''
            select
                a.id activity_id, a.subject, u.name activity_sc, a.description activity_note,
                a.startdatetime activity_start_date, a.durationinminutes activity_duration, a.createddate created_at,
                u.employeenumber employee_number, e.id engagement_id, e.sc_product__c demo_product,
                coalesce(e.account__c, o.accountid) account_id, e.opportunity__c opportunity_id,
                o.substage__c op_substage, o.stagename op_stage, o.forecastcategory op_forecast_category
            from sales_dm.event_n_dim a
            join sales_dm.user_n_dim u on u.id = a.ownerid
            left join sales_dm.engagement_n_dim e on e.id = a.whatid
            left join sales_dm.opty_n_dim o on o.id = e.opportunity__c
            where a.cadence_name__c = 'Created by Screenflow Guide'
            and a.isdeleted = 0
            and a.description not like '#awscredit%'
            and a.description not like '#azurecredit'
            and a.description not like '#googlecloudcredit'
            and a.description not like 'test'
            and a.description not like 'test - please delete'
            and a.description not like 'TEST PLEASE DELETE'
            and a.description not like 'UATTESTING Testing - please delete'
            and a.description not like 'Confirming Tech Win %'
            and a.subject not like '<10@% %' escape '@'
            and a.subject not like '25@% %' escape '@'
            and a.subject not like '75 @% %' escape '@'
            and a.subject not like '75@% %' escape '@'
            and a.subject not like '>90@% %' escape '@'
            and a.subject not like 'for Close Date %'
            and a.subject not like 'Confirming Tech Win Risk%'
            and a.subject not like 'Opportunity-Gut Call%'
            and a.subject not like 'Reconfirmed Risk Call%'
            and a.subject not like 'Reconfirmed: Tech Win Risk%'
            and a.subject not like 'Tech Win Risk%'
        '''
        return self.q(sql)


class PresalesAutomationDatabase(fort.PostgresDatabase):
    def get_activity(self, activity_id):
        sql = '''
            select activity_id
            from activity
            where activity_id = %(activity_id)s
        '''
        params = {
            'activity_id': activity_id
        }
        return self.q_one(sql, params)

    def add_activity(self, params):
        columns = (
            'opportunity_id', 'engagement_id', 'activity_id', 'activity_category', 'activity_sc', 'activity_type',
            'activity_location', 'activity_qualifier', 'activity_note', 'activity_start_date', 'activity_duration',
            'demo_product', 'account_id', 'marketing_campaign', 'created_at', 'employee_number',
            'sales_forecast_revenue', 'enablement_type', 'op_substage', 'op_stage', 'op_forecast_category',
            'demo_on_unity'
        )
        for column in columns:
            if column not in params:
                params.update({column: None})
        sql = '''
            insert into activity (
                opportunity_id, engagement_id, activity_id, activity_category, activity_sc,
                activity_type, activity_location, activity_qualifier, activity_note,
                activity_start_date, activity_duration, demo_product, account_id,
                marketing_campaign, created_at, employee_number, sales_forecast_revenue,
                enablement_type, op_substage, op_stage, op_forecast_category, demo_on_unity
            ) values (
                %(opportunity_id)s, %(engagement_id)s, %(activity_id)s, %(activity_category)s, %(activity_sc)s,
                %(activity_type)s, %(activity_location)s, %(activity_qualifier)s, %(activity_note)s,
                %(activity_start_date)s, %(activity_duration)s, %(demo_product)s, %(account_id)s,
                %(marketing_campaign)s, %(created_at)s, %(employee_number)s, %(sales_forecast_revenue)s,
                %(enablement_type)s, %(op_substage)s, %(op_stage)s, %(op_forecast_category)s, %(demo_on_unity)s
            )
        '''
        self.u(sql, params)


class Settings:
    @property
    def oracle_dsn(self):
        return os.getenv('ORACLE_DSN')

    @property
    def oracle_username(self):
        return os.getenv('ORACLE_USERNAME')

    @property
    def oracle_password(self):
        return os.getenv('ORACLE_PASSWORD')

    @property
    def pa_db(self):
        return os.getenv('PA_DB')


def migrate_activity(activity_data, pa_db):
    params = {
        'activity_id': activity_data.get('activity_id'),
        'activity_sc': activity_data.get('activity_sc'),
        'activity_note': activity_data.get('activity_note'),
        'activity_start_date': activity_data.get('activity_start_date'),
        'activity_duration': activity_data.get('activity_duration'),
        'activity_location': 'Remote',
        'created_at': activity_data.get('created_at'),
        'employee_number': activity_data.get('employee_number'),
        'op_substage': activity_data.get('op_substage'),
        'op_stage': activity_data.get('op_stage'),
        'op_forecast_category': activity_data.get('op_forecast_category')
    }
    subject = activity_data.get('subject')
    try:
        subject, activity_qualifier = subject.rsplit('-', 1)
    except ValueError:
        return False
    if activity_qualifier in ('Consume'):
        params.update({'activity_qualifier': activity_qualifier})
        subject, activity_type = subject.rsplit('-', 1)
        if activity_type in ('Product/technical training'):
            params.update({
                'activity_type': activity_type,
                'activity_category': 'Enablement'
            })
            pa_db.add_activity(params)
            return True
    if activity_qualifier in ('Consume Materials', 'Deliver Enablement', 'Develop Enablement Content', 'Lead (solo)',
                              'Lead (w/mentor)', 'Mentor', 'Shadow'):
        params.update({'activity_qualifier': activity_qualifier})
        subject, activity_type = subject.rsplit('-', 1)
        if activity_type == 'Technical/Product Training  Discovery':
            activity_type = 'Discovery'
            subject = f'{subject}-Technical/Product Training'
        if activity_type == 'Technical/Product Training  Not Certification Enablement':
            activity_type = 'Not Certification Enablement'
            subject = f'{subject}-Technical/Product Training'
        if activity_type == 'Cloud DW & DL Certification  Demonstrate':
            activity_type = 'Demonstrate'
            subject = f'{subject}-Cloud DW & DL Certification'
        if activity_type.strip() in ('Demonstrate', 'Discovery', 'Not Certification Enablement', 'Present'):
            params.update({
                'activity_type': activity_type.strip(),
                'opportunity_id': 'Enablement',
                'engagement_id': 'a0A3f000000HEaPEAW',
                'activity_category': 'Enablement',
                'account_id': 'Enablement',
            })
            subject, enablement_type = subject.rsplit('-', 1)
            if enablement_type.strip() == '':
                enablement_type = 'Technical/Product Training'
            if enablement_type.strip() in ('Cloud DW & DL Certification', 'Ecosystem (External)', 'Onboarding',
                                           'Snowflake (Internal)', 'Soft Skills', 'Technical/Product Training'):
                params.update({'enablement_type': enablement_type.strip()})
                pa_db.add_activity(params)
                return True
    if activity_qualifier in ('Deliver', 'Develop', 'Execution', 'Preparation'):
        params.update({'activity_qualifier': activity_qualifier})
        subjet, activity_type = subject.rsplit('-', 1)
        if activity_type in ('Trade Show/Event'):
            params.update({
                'activity_type': activity_type,
                'opportunity_id': 'Marketing Event',
                'activity_category': 'Marketing Event',
                'account_id': 'Marketing Event'
            })
            pa_db.add_activity(params)
            return True
        if activity_type in ('Post Sales Support', 'Sales Support', 'Sale Support'):
            activity_type = 'Post-Sales Support'
        if activity_type.strip() in ('Architecture Review', 'Business Review', 'Custom Demo',
                                     'Demand Gen (log preso and demo here)', 'Demo', 'Discovery', 'Environment Request',
                                     'Implementation Plan', 'Meeting', 'POC', 'Post-Sales Support', 'Presentation',
                                     'RFI/RFP', 'Security Document', 'Trial Support', 'Workshop'):
            params.update({
                'activity_type': activity_type.strip(),
                'engagement_id': activity_data.get('engagement_id'),
                'demo_product': activity_data.get('demo_product'),
                'account_id': activity_data.get('account_id'),
                'opportunity_id': activity_data.get('opportunity_id')
            })
            if activity_data.get('opportunity_id') is None:
                params.update({'activity_category': 'Account'})
            else:
                params.update({'activity_category': 'Opportunity'})
            pa_db.add_activity(params)
            return True
    # print(f'activity_qualifier: {activity_qualifier!r}, activity_type: {activity_type!r}')
    return False


def main():
    oracle_db = OracleDatabase(Settings())
    pa_db = PresalesAutomationDatabase(Settings().pa_db)
    found_count = 0
    migrated_count = 0
    missing_count = 0
    for row in oracle_db.get_presales_automation_activities():
        activity_id = row.get('activity_id')
        found = pa_db.get_activity(activity_id)
        if found is None:
            result = migrate_activity(row, pa_db)
            if result:
                migrated_count += 1
                print(f'{activity_id} ✓')
            else:
                missing_count += 1
                print(f'{activity_id} ✗')
                break
        else:
            found_count += 1
    print(f'Found {found_count}, migrated {migrated_count}, missing {missing_count}')


def handle_signal(_signal, _frame):
    sys.exit()


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, handle_signal)
    main()

# Found 138289, migrated 40, missing 2731
