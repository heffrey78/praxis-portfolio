import { Link } from 'react-router-dom';
import { Button } from '@mui/material';

export default function NotFound() {
  return (
    <div 
      className="flex flex-col items-center justify-center min-h-[50vh] space-y-4"
      role="alert"
      aria-live="assertive"
    >
      <h1 className="text-2xl font-bold">Page Not Found</h1>
      <p className="text-gray-600">Sorry, we couldn't find the page you're looking for.</p>
      <Button
        component={Link}
        to="/"
        variant="contained"
        color="primary"
        aria-label="Back to home"
      >
        Back to Home
      </Button>
    </div>
  );
} 