import fort
import os


class Database(fort.PostgresDatabase):
    def get_opportunity_ids(self):
        sql = '''
            select distinct opportunity_id
            from gut_call
            where expected_tech_win_date is null or gut_call_type is null or tech_win_stage is null
            order by opportunity_id
        '''
        return [r.get('opportunity_id') for r in self.q(sql)]

    def get_activities(self, opportunity_id: str):
        sql = '''
            select activity_id, expected_tech_win_date, gut_call_type, tech_win_stage
            from gut_call
            where opportunity_id = %(opportunity_id)s
            order by gut_call_date
        '''
        params = {
            'opportunity_id': opportunity_id
        }
        return self.q(sql, params)

    def update_date(self, activity_id: str, date):
        sql = '''
            update gut_call
            set expected_tech_win_date = %(date)s
            where activity_id = %(activity_id)s
        '''
        params = {
            'date': date,
            'activity_id': activity_id
        }
        self.u(sql, params)

    def update_rating(self, activity_id: str, rating: str):
        sql = '''
            update gut_call
            set gut_call_type = %(rating)s
            where activity_id = %(activity_id)s
        '''
        params = {
            'rating': rating,
            'activity_id': activity_id
        }
        self.u(sql, params)

    def update_stage(self, activity_id: str, stage: str):
        sql = '''
            update gut_call
            set tech_win_stage = %(stage)s
            where activity_id = %(activity_id)s
        '''
        params = {
            'stage': stage,
            'activity_id': activity_id
        }
        self.u(sql, params)


def process_opportunity(db: Database, opportunity_id: str):
    prev_date = None
    prev_rating = None
    prev_stage = None
    for activity in db.get_activities(opportunity_id):
        activity_id = activity.get('activity_id')

        curr_date = activity.get('expected_tech_win_date')
        if curr_date is None and prev_date is not None:
            print(f'{activity_id} / update date to {prev_date}')
            db.update_date(activity_id, prev_date)
        else:
            prev_date = curr_date

        curr_rating = activity.get('gut_call_type')
        if curr_rating is None and prev_rating is not None:
            print(f'{activity_id} / update rating to {prev_rating}')
            db.update_rating(activity_id, prev_rating)
        else:
            prev_rating = curr_rating

        curr_stage = activity.get('tech_win_stage')
        if curr_stage is None and prev_stage is not None:
            print(f'{activity_id} / update stage to {prev_stage}')
            db.update_stage(activity_id, prev_stage)
        else:
            prev_stage = curr_stage


def main():
    dsn = os.getenv('DB')
    db = Database(dsn, maxconn=10)
    opportunity_ids = db.get_opportunity_ids()
    total = len(opportunity_ids)
    for i, opportunity_id in enumerate(opportunity_ids, start=1):
        index = str(i).rjust(len(str(total)), '0')
        print(f'Checking {opportunity_id} ({index} of {total})')
        process_opportunity(db, opportunity_id)


if __name__ == '__main__':
    main()
