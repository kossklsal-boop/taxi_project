import os
import math
import psycopg2
from psycopg2 import pool
from flask import Flask, jsonify, request, g
from flask_cors import CORS
from pydantic import BaseModel, ValidationError
from dotenv import load_dotenv
from enum import Enum


load_dotenv()

app = Flask(__name__)
CORS(app)


class FareStatus(str, Enum):
    NOT_REQUESTED = 'not_requested'
    PENDING = 'pending'
    CALCULATED = 'calculated'
    FAILED = 'failed'


db_pool = pool.SimpleConnectionPool(
    1, 10,
    host=os.getenv('DB_HOST', 'localhost'),
    port=os.getenv('DB_PORT', '5432'),
    database=os.getenv('DB_NAME', 'main_db'),
    user=os.getenv('DB_USER', 'admin'),
    password=os.getenv('DB_PASS', 'secret_password')
)


@app.teardown_appcontext
def close_connection(exception):
    conn = g.pop('db', None)
    if conn is not None:
        db_pool.putconn(conn)


def get_db():
    if 'db' not in g:
        g.db = db_pool.getconn()
    return g.db


class TariffCreate(BaseModel):
    code: str
    base_fare_minor: int
    per_km_minor: int
    per_minute_minor: int
    minimum_fare_minor: int
    currency: str = 'RUB'


class TripCompletedEvent(BaseModel):
    event_id: str
    event_type: str
    trip_id: int
    tariff_code: str
    actual_distance_m: int
    actual_duration_seconds: int
    completed_at: str


def init_db():
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS tariffs (
                    id SERIAL PRIMARY KEY,
                    code VARCHAR(50) UNIQUE NOT NULL,
                    base_fare_minor INTEGER NOT NULL,
                    per_km_minor INTEGER NOT NULL,
                    per_minute_minor INTEGER NOT NULL,
                    minimum_fare_minor INTEGER NOT NULL,
                    currency VARCHAR(10) DEFAULT 'RUB' NOT NULL
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS fares (
                    id SERIAL PRIMARY KEY,
                    trip_id INTEGER UNIQUE NOT NULL,
                    distance_units INTEGER NOT NULL,
                    duration_units INTEGER NOT NULL,
                    amount_minor INTEGER NOT NULL,
                    currency VARCHAR(10) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS events (
                    id SERIAL PRIMARY KEY,
                    event_id VARCHAR(100) UNIQUE NOT NULL,
                    event_type VARCHAR(50) NOT NULL,
                    trip_id INTEGER NOT NULL,
                    tariff_code VARCHAR(50) NOT NULL,
                    actual_distance_m INTEGER NOT NULL,
                    actual_duration_seconds INTEGER NOT NULL,
                    completed_at TIMESTAMP NOT NULL,
                    processed BOOLEAN DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
    finally:
        db_pool.putconn(conn)


init_db()


@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'pricing_service'})


@app.route('/api/v1/tariffs', methods=['POST'])
def create_tariff():
    try:
        data = TariffCreate(**request.json)
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO tariffs 
                (code, base_fare_minor, per_km_minor, per_minute_minor, minimum_fare_minor, currency)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING code, base_fare_minor, per_km_minor, per_minute_minor, 
                          minimum_fare_minor, currency
            """, (data.code, data.base_fare_minor, data.per_km_minor, 
                  data.per_minute_minor, data.minimum_fare_minor, data.currency))
            row = cur.fetchone()
            conn.commit()
            tariff = {
                'code': row[0],
                'base_fare_minor': row[1],
                'per_km_minor': row[2],
                'per_minute_minor': row[3],
                'minimum_fare_minor': row[4],
                'currency': row[5]
            }
        return jsonify(tariff), 201
    except ValidationError as e:
        return jsonify({'error': {'code': 'VALIDATION_ERROR', 'message': str(e.errors())}}), 400
    except psycopg2.IntegrityError:
        conn.rollback()
        return jsonify({'error': {'code': 'DUPLICATE_TARIFF', 'message': 'Tariff already exists'}}), 409
    except Exception as e:
        conn.rollback()
        return jsonify({'error': {'code': 'INTERNAL_ERROR', 'message': str(e)}}), 500


@app.route('/api/v1/tariffs/<tariff_code>', methods=['GET'])
def get_tariff(tariff_code):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("""
            SELECT code, base_fare_minor, per_km_minor, per_minute_minor, 
                   minimum_fare_minor, currency
            FROM tariffs WHERE code = %s
        """, (tariff_code,))
        row = cur.fetchone()
        if not row:
            return jsonify({'error': {'code': 'TARIFF_NOT_FOUND', 'message': 'Tariff not found'}}), 404
        tariff = {
            'code': row[0],
            'base_fare_minor': row[1],
            'per_km_minor': row[2],
            'per_minute_minor': row[3],
            'minimum_fare_minor': row[4],
            'currency': row[5]
        }
    return jsonify(tariff)


@app.route('/internal/v1/events/trip-completed', methods=['POST'])
def process_trip_completed():
    try:
        data = TripCompletedEvent(**request.json)
        conn = get_db()
        with conn.cursor() as cur:
            # Идемпотентность по event_id
            cur.execute("SELECT processed FROM events WHERE event_id = %s", (data.event_id,))
            existing_event = cur.fetchone()
            if existing_event:
                if existing_event[0]:
                    # Событие уже обработано - возвращаем существующий fare
                    cur.execute("""
                        SELECT trip_id, distance_units, duration_units, amount_minor, currency
                        FROM fares WHERE trip_id = %s
                    """, (data.trip_id,))
                    fare_row = cur.fetchone()
                    if fare_row:
                        fare = {
                            'trip_id': fare_row[0],
                            'distance_units': fare_row[1],
                            'duration_units': fare_row[2],
                            'amount_minor': fare_row[3],
                            'currency': fare_row[4]
                        }
                        return jsonify(fare)
                conn.rollback()
                return jsonify({'error': {'code': 'EVENT_ALREADY_EXISTS', 'message': 'Event already exists but not processed'}}), 409
            
            # Уникальность расчёта по trip_id
            cur.execute("SELECT trip_id FROM fares WHERE trip_id = %s", (data.trip_id,))
            if cur.fetchone():
                conn.rollback()
                return jsonify({'error': {'code': 'FARE_ALREADY_EXISTS', 'message': 'Fare already calculated for this trip'}}), 409
            
            # Получаем тариф
            cur.execute("""
                SELECT base_fare_minor, per_km_minor, per_minute_minor, 
                       minimum_fare_minor, currency
                FROM tariffs WHERE code = %s
            """, (data.tariff_code,))
            tariff = cur.fetchone()
            if not tariff:
                conn.rollback()
                return jsonify({'error': {'code': 'TARIFF_NOT_FOUND', 'message': 'Tariff not found'}}), 404
            
            # Рассчитываем стоимость
            distance_units = math.ceil(data.actual_distance_m / 1000)
            duration_units = math.ceil(data.actual_duration_seconds / 60)
            
            amount = (tariff[0] + distance_units * tariff[1] + duration_units * tariff[2])
            final_amount = max(amount, tariff[3])
            
            # Атомарно сохраняем событие и расчёт
            cur.execute("""
                INSERT INTO events 
                (event_id, event_type, trip_id, tariff_code, actual_distance_m, 
                 actual_duration_seconds, completed_at, processed)
                VALUES (%s, %s, %s, %s, %s, %s, %s, TRUE)
            """, (data.event_id, data.event_type, data.trip_id, data.tariff_code,
                  data.actual_distance_m, data.actual_duration_seconds, data.completed_at))
            
            cur.execute("""
                INSERT INTO fares 
                (trip_id, distance_units, duration_units, amount_minor, currency)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING trip_id, distance_units, duration_units, amount_minor, currency
            """, (data.trip_id, distance_units, duration_units, final_amount, tariff[4]))
            
            fare_row = cur.fetchone()
            conn.commit()
            
            fare = {
                'trip_id': fare_row[0],
                'distance_units': fare_row[1],
                'duration_units': fare_row[2],
                'amount_minor': fare_row[3],
                'currency': fare_row[4]
            }
        return jsonify(fare), 201
    except ValidationError as e:
        return jsonify({'error': {'code': 'VALIDATION_ERROR', 'message': str(e.errors())}}), 400
    except Exception as e:
        conn.rollback()
        return jsonify({'error': {'code': 'INTERNAL_ERROR', 'message': str(e)}}), 500


@app.route('/api/v1/trips/<int:trip_id>/fare', methods=['GET'])
def get_fare(trip_id):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("""
            SELECT trip_id, distance_units, duration_units, amount_minor, currency
            FROM fares WHERE trip_id = %s
        """, (trip_id,))
        row = cur.fetchone()
        if not row:
            return jsonify({'error': {'code': 'FARE_NOT_FOUND', 'message': 'Fare not found'}}), 404
        fare = {
            'trip_id': row[0],
            'distance_units': row[1],
            'duration_units': row[2],
            'amount_minor': row[3],
            'currency': row[4]
        }
    return jsonify(fare)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
