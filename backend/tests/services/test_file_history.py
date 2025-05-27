"""Tests for the FileHistoryManager."""
import pytest
import tempfile
import json
from pathlib import Path
from src.services.history.file_history import FileHistoryManager


class TestFileHistoryManager:
    """Test cases for FileHistoryManager."""
    
    def setup_method(self):
        """Set up test environment with temporary directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.base_path = Path(self.temp_dir)
        self.manager = FileHistoryManager(self.base_path)
    
    def teardown_method(self):
        """Clean up test environment."""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    @pytest.mark.asyncio
    async def test_load_nonexistent_session(self):
        """Test loading history for a session that doesn't exist."""
        # Act
        history, last_agent, context = await self.manager.load_history("nonexistent")
        
        # Assert
        assert history == []
        assert last_agent is None
        assert context == {"session_id": "nonexistent", "state": "initial"}
    
    @pytest.mark.asyncio
    async def test_save_and_load_history(self):
        """Test saving and then loading history."""
        # Arrange
        session_id = "test_session"
        history = [
            {"role": "user", "content": "Hello"},
            {"role": "agent", "content": "Hi there!"}
        ]
        agent_name = "test_agent"
        context = {"session_id": session_id, "state": "active", "data": "test"}
        
        # Act - Save
        await self.manager.save_history(session_id, history, agent_name, context)
        
        # Act - Load
        loaded_history, loaded_agent, loaded_context = await self.manager.load_history(session_id)
        
        # Assert
        assert loaded_history == history
        assert loaded_agent == agent_name
        assert loaded_context == context
    
    @pytest.mark.asyncio
    async def test_list_sessions(self):
        """Test listing all sessions."""
        # Arrange
        session1 = "session_1"
        session2 = "session_2"
        
        await self.manager.save_history(session1, [], "agent1", {})
        await self.manager.save_history(session2, [], "agent2", {})
        
        # Act
        sessions = await self.manager.list_sessions()
        
        # Assert
        assert len(sessions) == 2
        assert session1 in sessions
        assert session2 in sessions
    
    @pytest.mark.asyncio
    async def test_clear_history(self):
        """Test clearing history for a session."""
        # Arrange
        session_id = "test_session"
        await self.manager.save_history(session_id, [{"test": "data"}], "agent", {})
        
        # Verify it exists
        sessions = await self.manager.list_sessions()
        assert session_id in sessions
        
        # Act
        await self.manager.clear_history(session_id)
        
        # Assert
        sessions = await self.manager.list_sessions()
        assert session_id not in sessions
        
        # Loading should return empty
        history, agent, context = await self.manager.load_history(session_id)
        assert history == []
        assert agent is None
    
    @pytest.mark.asyncio
    async def test_overwrite_history(self):
        """Test overwriting existing history."""
        # Arrange
        session_id = "test_session"
        original_history = [{"role": "user", "content": "first"}]
        new_history = [{"role": "user", "content": "updated"}]
        
        # Save original
        await self.manager.save_history(session_id, original_history, "agent1", {})
        
        # Act - Overwrite
        await self.manager.save_history(session_id, new_history, "agent2", {"updated": True})
        
        # Assert
        history, agent, context = await self.manager.load_history(session_id)
        assert history == new_history
        assert agent == "agent2"
        assert context == {"updated": True}
    
    def test_get_session_file(self):
        """Test the session file path generation."""
        # Act
        file_path = self.manager._get_session_file("test_session")
        
        # Assert
        assert file_path == self.base_path / "test_session_history.json"
        assert file_path.suffix == ".json" 