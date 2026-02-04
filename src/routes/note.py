from flask import Blueprint, jsonify, request
from src.models.note import Note, db
import json
from datetime import datetime
import g4f

note_bp = Blueprint('note', __name__)

@note_bp.route('/translate', methods=['POST'])
def translate_note():
    """Translate note title and content"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        title = data.get('title', '')
        content = data.get('content', '')
        target_lang = data.get('target_language', 'English')
        
        if not title and not content:
            return jsonify({'error': 'No text to translate'}), 400

        prompt = f"""
        Translate the following note content to {target_lang}.
        
        Title:
        {title}
        
        Content:
        {content}
        
        Return the result in JSON format with keys 'title' and 'content'. 
        Only return the JSON object, no other text.
        """
        
        try:
            response = g4f.ChatCompletion.create(
                model=g4f.models.gpt_4,
                messages=[{"role": "user", "content": prompt}],
            )
            
            # Extract JSON from response (sometimes models add markdown code blocks)
            result_text = response
            if isinstance(response, str):
                result_text = response
            
            # simple cleanup if markdown code blocks are present
            if "```json" in result_text:
                result_text = result_text.split("```json")[1].split("```")[0]
            elif "```" in result_text:
                result_text = result_text.split("```")[1].split("```")[0]
                
            translated_data = json.loads(result_text.strip())
            
            return jsonify({
                'title': translated_data.get('title', title),
                'content': translated_data.get('content', content)
            })
            
        except Exception as e:
            print(f"Translation error: {e}")
            return jsonify({'error': 'Translation failed. Please try again.'}), 500
            
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@note_bp.route('/notes', methods=['GET'])
def get_notes():
    """Get all notes, ordered by most recently updated"""
    notes = Note.query.order_by(Note.updated_at.desc()).all()
    return jsonify([note.to_dict() for note in notes])

@note_bp.route('/notes', methods=['POST'])
def create_note():
    """Create a new note"""
    try:
        data = request.json
        if not data or 'title' not in data or 'content' not in data:
            return jsonify({'error': 'Title and content are required'}), 400
        
        # Process tags
        tags_json = None
        tags_input = data.get('tags')
        if tags_input is not None:
            if isinstance(tags_input, list):
                tags_json = json.dumps(tags_input)
            elif isinstance(tags_input, str):
                try:
                    parsed = json.loads(tags_input)
                    if isinstance(parsed, list):
                        tags_json = tags_input
                    else:
                        tags_json = json.dumps([str(parsed)])
                except (json.JSONDecodeError, TypeError):
                    tags_list = [t.strip() for t in tags_input.split(',') if t.strip()]
                    tags_json = json.dumps(tags_list)
        
        # Process dates
        event_start_date = None
        if data.get('event_start_date'):
            try:
                event_start_date = datetime.fromisoformat(data['event_start_date'])
            except ValueError:
                pass
                
        event_end_date = None
        if data.get('event_end_date'):
            try:
                event_end_date = datetime.fromisoformat(data['event_end_date'])
            except ValueError:
                pass
                
        if event_start_date and event_end_date and event_end_date < event_start_date:
             return jsonify({'error': 'Event end date must be after start date'}), 400

        note = Note(
            title=data['title'], 
            content=data['content'],
            tags=tags_json,
            event_start_date=event_start_date,
            event_end_date=event_end_date
        )
        db.session.add(note)
        db.session.commit()
        return jsonify(note.to_dict()), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@note_bp.route('/notes/<int:note_id>', methods=['GET'])
def get_note(note_id):
    """Get a specific note by ID"""
    note = Note.query.get_or_404(note_id)
    return jsonify(note.to_dict())

@note_bp.route('/notes/<int:note_id>', methods=['PUT'])
def update_note(note_id):
    """Update a specific note"""
    try:
        note = Note.query.get_or_404(note_id)
        data = request.json
        
        if not data:
            return jsonify({'error': 'No data provided'}), 400
        
        note.title = data.get('title', note.title)
        note.content = data.get('content', note.content)

        if 'tags' in data:
            tags_input = data.get('tags')
            tags_json = None
            if tags_input is not None:
                if isinstance(tags_input, list):
                    tags_json = json.dumps(tags_input)
                elif isinstance(tags_input, str):
                    try:
                        parsed = json.loads(tags_input)
                        if isinstance(parsed, list):
                            tags_json = tags_input
                        else:
                            tags_json = json.dumps([str(parsed)])
                    except (json.JSONDecodeError, TypeError):
                        tags_list = [t.strip() for t in tags_input.split(',') if t.strip()]
                        tags_json = json.dumps(tags_list)
            note.tags = tags_json

        start_date = note.event_start_date
        if 'event_start_date' in data:
            try:
                start_date = datetime.fromisoformat(data['event_start_date']) if data['event_start_date'] else None
            except ValueError: pass

        end_date = note.event_end_date
        if 'event_end_date' in data:
            try:
                end_date = datetime.fromisoformat(data['event_end_date']) if data['event_end_date'] else None
            except ValueError: pass

        if start_date and end_date and end_date < start_date:
             return jsonify({'error': 'Event end date must be after start date'}), 400

        note.event_start_date = start_date
        note.event_end_date = end_date

        db.session.commit()
        return jsonify(note.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@note_bp.route('/notes/<int:note_id>', methods=['DELETE'])
def delete_note(note_id):
    """Delete a specific note"""
    try:
        note = Note.query.get_or_404(note_id)
        db.session.delete(note)
        db.session.commit()
        return '', 204
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@note_bp.route('/notes/search', methods=['GET'])
def search_notes():
    """Search notes by title or content"""
    query = request.args.get('q', '')
    if not query:
        return jsonify([])
    
    notes = Note.query.filter(
        (Note.title.contains(query)) | (Note.content.contains(query))
    ).order_by(Note.updated_at.desc()).all()
    
    return jsonify([note.to_dict() for note in notes])

