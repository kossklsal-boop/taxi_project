import os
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


class DriverStatus(str, Enum):
    AVAILABLE = 'available'
    ON_TRIP = 'on_trip'
    OFFLINE = 'offline'
    BLOCKED = 'blocked'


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


class DriverCreate(BaseModel):
    driver_reference: str
    display_name: str
    vehicle_reference: str
    vehicle_type: str


class DriverAssign(BaseModel):
    trip_id: int


def init_db():
    conn = db_pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS drivers (
                    id SERIAL PRIMARY KEY,
                    driver_reference VARCHAR(100) UNIQUE NOT NULL,
                    display_name VARCHAR(100) NOT NULL,
                    vehicle_reference VARCHAR(100) NOT NULL,
                    vehicle_type VARCHAR(50) NOT NULL,
                    status VARCHAR(20) DEFAULT 'available' NOT NULL,
                    current_trip_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
    finally:
        db_pool.putconn(conn)


init_db()


@app.route('/health')
def health():
    return jsonify({'status': 'healthy', 'service': 'drivers_service'})


@app.route('/api/v1/drivers', methods=['GET'])
def get_drivers():
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, driver_reference, display_name, vehicle_reference, 
                   vehicle_type, status, current_trip_id
            FROM drivers
        """)
        drivers = [
            {
                'id': row[0],
                'driver_reference': row[1],
                'display_name': row[2],
                'vehicle_reference': row[3],
                'vehicle_type': row[4],
                'status': row[5],
                'current_trip_id': row[6]
            }
            for row in cur.fetchall()
        ]
    return jsonify(drivers)


@app.route('/api/v1/drivers', methods=['POST'])
def create_driver():
    try:
        data = DriverCreate(**request.json)
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO drivers 
                (driver_reference, display_name, vehicle_reference, vehicle_type, status)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id, driver_reference, display_name, vehicle_reference, 
                          vehicle_type, status, current_trip_id
            """, (data.driver_reference, data.display_name, 
                  data.vehicle_reference, data.vehicle_type, DriverStatus.AVAILABLE))
            row = cur.fetchone()
            conn.commit()
            driver = {
                'id': row[0],
                'driver_reference': row[1],
                'display_name': row[2],
                'vehicle_reference': row[3],
                'vehicle_type': row[4],
                'status': row[5],
                'current_trip_id': row[6]
            }
        return jsonify(driver), 201
    except ValidationError as e:
        return jsonify({'error': {'code': 'VALIDATION_ERROR', 'message': str(e.errors())}}), 400
    except psycopg2.IntegrityError:
        conn.rollback()
        return jsonify({'error': {'code': 'DUPLICATE_DRIVER', 'message': 'Driver already exists'}}), 409
    except Exception as e:
        conn.rollback()
        return jsonify({'error': {'code': 'INTERNAL_ERROR', 'message': str(e)}}), 500


@app.route('/api/v1/drivers/<int:driver_id>', methods=['GET'])
def get_driver(driver_id):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, driver_reference, display_name, vehicle_reference, 
                   vehicle_type, status, current_trip_id
            FROM drivers WHERE id = %s
        """, (driver_id,))
        row = cur.fetchone()
        if not row:
            return jsonify({'error': {'code': 'DRIVER_NOT_FOUND', 'message': 'Driver not found'}}), 404
        driver = {
            'id': row[0],
            'driver_reference': row[1],
            'display_name': row[2],
            'vehicle_reference': row[3],
            'vehicle_type': row[4],
            'status': row[5],
            'current_trip_id': row[6]
        }
    return jsonify(driver)


@app.route('/internal/v1/drivers/<int:driver_id>/assign', methods=['POST'])
def assign_driver(driver_id):
    try:
        data = DriverAssign(**request.json)
        conn = get_db()
        with conn.cursor() as cur:
            # Атомарное назначение с блокировкой
            cur.execute("""
                UPDATE drivers 
                SET status = %s, current_trip_id = %s
                WHERE id = %s AND status = %s
                RETURNING id, driver_reference, display_name, vehicle_reference, 
                          vehicle_type, status, current_trip_id
            """, (DriverStatus.ON_TRIP, data.trip_id, driver_id, DriverStatus.AVAILABLE))
            row = cur.fetchone()
            if not row:
                conn.rollback()
                return jsonify({'error': {'code': 'DRIVER_NOT_AVAILABLE', 'message': 'Driver is not available or not found'}}), 409
            conn.commit()
            driver = {
                'id': row[0],
                'driver_reference': row[1],
                'display_name': row[2],
                'vehicle_reference': row[3],
                'vehicle_type': row[4],
                'status': row[5],
                'current_trip_id': row[6]
            }
        return jsonify(driver)
    except ValidationError as e:
        return jsonify({'error': {'code': 'VALIDATION_ERROR', 'message': str(e.errors())}}), 400
    except Exception as e:
        conn.rollback()
        return jsonify({'error': {'code': 'INTERNAL_ERROR', 'message': str(e)}}), 500


@app.route('/internal/v1/drivers/<int:driver_id>/release', methods=['POST'])
def release_driver(driver_id):
    try:
        conn = get_db()
        with conn.cursor() as cur:
            # Идемпотентное освобождение
            cur.execute("""
                UPDATE drivers 
                SET status = %s, current_trip_id = NULL
                WHERE id = %s AND status = %s
                RETURNING id, driver_reference, display_name, vehicle_reference, 
                          vehicle_type, status, current_trip_id
            """, (DriverStatus.AVAILABLE, driver_id, DriverStatus.ON_TRIP))
            row = cur.fetchone()
            if not row:
                # Проверяем, существует ли водитель
                cur.execute("SELECT status FROM drivers WHERE id = %s", (driver_id,))
                driver = cur.fetchone()
                if not driver:
                    conn.rollback()
                    return jsonify({'error': {'code': 'DRIVER_NOT_FOUND', 'message': 'Driver not found'}}), 404
                if driver[0] != DriverStatus.ON_TRIP:
                    # Уже освобожден - идемпотентность
                    conn.rollback()
                    cur.execute("""
                        SELECT id, driver_reference, display_name, vehicle_reference, 
                               vehicle_type, status, current_trip_id
                        FROM drivers WHERE id = %s
                    """, (driver_id,))
                    row = cur.fetchone()
                    driver = {
                        'id': row[0],
                        'driver_reference': row[1],
                        'display_name': row[2],
                        'vehicle_reference': row[3],
                        'vehicle_type': row[4],
                        'status': row[5],
                        'current_trip_id': row[6]
                    }
                    return jsonify(driver)
            conn.commit()
            driver = {
                'id': row[0],
                'driver_reference': row[1],
                'display_name': row[2],
                'vehicle_reference': row[3],
                'vehicle_type': row[4],
                'status': row[5],
                'current_trip_id': row[6]
            }
        return jsonify(driver)
    except Exception as e:
        conn.rollback()
        return jsonify({'error': {'code': 'INTERNAL_ERROR', 'message': str(e)}}), 500


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
